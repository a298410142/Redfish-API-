"""測試執行器：篩選、排序、寫入閘控、進度回報."""

from __future__ import annotations

import time
import traceback
from typing import Callable

from . import __version__
from .client import RedfishClient, RedfishClientError, REDFISH_ROOT
from .models import ResultStatus, RunSummary, TestResult, now_iso
from .registry import (
    CATEGORIES, REGISTRY, FailTest, SkipTest, TestCase, TestContext,
)

ProgressCallback = Callable[[TestResult, int, int], None]


def select_tests(config) -> list[TestCase]:
    """依設定篩選並排序測試案例."""
    cases = list(REGISTRY.values())

    wanted_categories = config.categories or [c for c in CATEGORIES if c != "Write"]
    wanted = {c.lower() for c in wanted_categories}
    cases = [c for c in cases if c.category.lower() in wanted or c.writes]

    # 寫入閘控：未啟用 → 全部排除；啟用 → 依群組篩選
    if not config.enable_write:
        cases = [c for c in cases if not c.writes]
    elif config.write_groups:
        groups = set(config.write_groups)
        cases = [c for c in cases if not c.writes or c.write_group in groups]

    if config.include:
        ids = {i.upper() for i in config.include}
        cases = [c for c in cases if c.test_id.upper() in ids]
    if config.exclude:
        ids = {i.upper() for i in config.exclude}
        cases = [c for c in cases if c.test_id.upper() not in ids]

    cat_order = {name: i for i, name in enumerate(CATEGORIES)}
    cases.sort(key=lambda c: (cat_order.get(c.category, 99), c.order, c.test_id))
    return cases


class Runner:
    def __init__(self, config, on_test_done: ProgressCallback | None = None):
        self.config = config
        self.on_test_done = on_test_done
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def run(self) -> RunSummary:
        summary = RunSummary(host=self.config.host, tool_version=__version__,
                             started_at=now_iso())
        start = time.monotonic()
        cases = select_tests(self.config)
        client = RedfishClient(self.config)
        ctx = TestContext(client=client, config=self.config)

        connected = self._preflight(client, ctx, summary)

        try:
            total = len(cases)
            for i, case in enumerate(cases, 1):
                if self.cancelled:
                    result = self._make_result(case, ResultStatus.SKIP, "使用者中止執行")
                elif not connected:
                    result = self._make_result(
                        case, ResultStatus.ERROR, "無法連線至 BMC，未執行")
                else:
                    result = self._run_one(case, ctx)
                summary.results.append(result)
                if self.on_test_done:
                    self.on_test_done(result, i, total)
        finally:
            client.close()

        summary.finished_at = now_iso()
        summary.duration_s = time.monotonic() - start
        return summary

    # ---- 內部 ----
    def _preflight(self, client: RedfishClient, ctx: TestContext,
                   summary: RunSummary) -> bool:
        """連線 + 登入 + 收集裝置資訊。失敗回傳 False（後續全 ERROR）."""
        try:
            resp = client.get_unauthenticated(REDFISH_ROOT)
            if resp.status_code != 200:
                return False
        except RedfishClientError:
            return False
        try:
            client.login()
        except Exception:
            # 登入失敗仍繼續：認證測試本身會反映問題
            pass
        summary.device_info = self._collect_device_info(client, ctx)
        return True

    @staticmethod
    def _collect_device_info(client: RedfishClient, ctx: TestContext) -> dict:
        info: dict = {}
        root = client.get_json(REDFISH_ROOT) or {}
        info["RedfishVersion"] = root.get("RedfishVersion", "")
        info["ProductName"] = root.get("Product") or root.get("Name", "")
        ctx.cache["service_root"] = root

        systems_path = (root.get("Systems") or {}).get("@odata.id")
        if systems_path:
            col = client.get_json(systems_path) or {}
            members = [m.get("@odata.id") for m in col.get("Members", [])
                       if isinstance(m, dict)]
            ctx.cache["system_uris"] = [m for m in members if m]
            if ctx.cache["system_uris"]:
                sys0 = client.get_json(ctx.cache["system_uris"][0]) or {}
                info["Manufacturer"] = sys0.get("Manufacturer", "")
                info["Model"] = sys0.get("Model", "")
                info["SerialNumber"] = sys0.get("SerialNumber", "")
                info["BiosVersion"] = sys0.get("BiosVersion", "")
                info["PowerState"] = sys0.get("PowerState", "")

        managers_path = (root.get("Managers") or {}).get("@odata.id")
        if managers_path:
            col = client.get_json(managers_path) or {}
            members = [m.get("@odata.id") for m in col.get("Members", [])
                       if isinstance(m, dict)]
            ctx.cache["manager_uris"] = [m for m in members if m]
            if ctx.cache["manager_uris"]:
                mgr0 = client.get_json(ctx.cache["manager_uris"][0]) or {}
                info["BmcFirmwareVersion"] = mgr0.get("FirmwareVersion", "")

        chassis_path = (root.get("Chassis") or {}).get("@odata.id")
        if chassis_path:
            col = client.get_json(chassis_path) or {}
            members = [m.get("@odata.id") for m in col.get("Members", [])
                       if isinstance(m, dict)]
            ctx.cache["chassis_uris"] = [m for m in members if m]
        return info

    def _run_one(self, case: TestCase, ctx: TestContext) -> TestResult:
        result = self._make_result(case, ResultStatus.PASS, "")
        ctx.warnings = []
        ctx.notes = []
        ctx.client.set_recorder(result.evidence.append)
        start = time.monotonic()
        try:
            case.func(ctx)
            if ctx.warnings:
                result.status = ResultStatus.WARN
                result.message = "; ".join(ctx.warnings)
            else:
                result.message = "; ".join(ctx.notes) if ctx.notes else "通過"
        except SkipTest as exc:
            result.status = ResultStatus.SKIP
            result.message = str(exc)
        except FailTest as exc:
            result.status = ResultStatus.FAIL
            result.message = str(exc)
        except RedfishClientError as exc:
            result.status = ResultStatus.ERROR
            result.message = f"連線錯誤: {exc}"
        except Exception:
            result.status = ResultStatus.ERROR
            result.message = "未預期的例外:\n" + traceback.format_exc(limit=5)
        finally:
            ctx.client.set_recorder(None)
            result.duration_s = time.monotonic() - start
        return result

    @staticmethod
    def _make_result(case: TestCase, status: ResultStatus, message: str) -> TestResult:
        return TestResult(
            test_id=case.test_id, name=case.name, category=case.category,
            severity=case.severity, status=status, message=message,
            timestamp=now_iso(),
        )
