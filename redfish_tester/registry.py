"""測試案例註冊機制與 TestContext."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .models import Severity


class SkipTest(Exception):
    """測試標記為 SKIP（資源未實作等）."""


class FailTest(Exception):
    """測試標記為 FAIL."""


@dataclass
class TestCase:
    test_id: str
    name: str
    category: str
    severity: Severity
    writes: bool
    write_group: str | None
    order: int
    func: Callable


REGISTRY: dict[str, TestCase] = {}

# 全部類別（依執行順序）
CATEGORIES = [
    "Proto", "Auth", "Systems", "Chassis", "Managers",
    "Update", "Account", "Services", "Validation", "Errors", "Write",
]

WRITE_GROUPS = ["power", "power-cycle", "boot", "account", "network", "bmc-reset"]


def testcase(test_id: str, name: str, category: str, severity: Severity,
             writes: bool = False, write_group: str | None = None, order: int = 100):
    """裝飾器：註冊一個測試案例."""
    if category not in CATEGORIES:
        raise ValueError(f"未知測試類別: {category}")
    if writes and write_group not in WRITE_GROUPS:
        raise ValueError(f"寫入測試必須指定合法 write_group: {test_id}")

    def deco(func):
        if test_id in REGISTRY:
            raise ValueError(f"測試 ID 重複: {test_id}")
        REGISTRY[test_id] = TestCase(
            test_id=test_id, name=name, category=category, severity=severity,
            writes=writes, write_group=write_group, order=order, func=func,
        )
        return func

    return deco


@dataclass
class TestContext:
    """傳入每個測試函式的執行環境."""

    client: object  # RedfishClient
    config: object  # Config
    cache: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    # ---- 控制流 ----
    def skip(self, reason: str):
        raise SkipTest(reason)

    def fail(self, reason: str):
        raise FailTest(reason)

    def warn(self, message: str):
        self.warnings.append(message)

    def note(self, message: str):
        self.notes.append(message)

    def expect(self, condition: bool, message: str):
        """條件不成立即 FAIL."""
        if not condition:
            raise FailTest(message)

    # ---- 常用資源存取 ----
    def get_or_skip(self, path: str, desc: str = ""):
        """GET 資源；404/缺少 → SKIP，其餘錯誤 → FAIL。回傳解析後 JSON."""
        label = desc or path
        try:
            resp = self.client.get(path)
        except Exception as exc:  # 連線層錯誤
            raise FailTest(f"無法存取 {label}: {exc}")
        if resp.status_code == 404:
            raise SkipTest(f"{label} 未實作（404）")
        if resp.status_code != 200:
            raise FailTest(f"{label} 回應 HTTP {resp.status_code}")
        data = self.client.parse_json(resp)
        if data is None:
            raise FailTest(f"{label} 回應非合法 JSON")
        return data

    def get_or_fail(self, path: str, desc: str = ""):
        """GET 資源；任何非 200 → FAIL。回傳解析後 JSON."""
        label = desc or path
        try:
            resp = self.client.get(path)
        except Exception as exc:
            raise FailTest(f"無法存取 {label}: {exc}")
        if resp.status_code != 200:
            raise FailTest(f"{label} 回應 HTTP {resp.status_code}")
        data = self.client.parse_json(resp)
        if data is None:
            raise FailTest(f"{label} 回應非合法 JSON")
        return data

    def collection_members(self, path: str, desc: str = "") -> list[str]:
        """取得 collection 的 member @odata.id 清單；404 → SKIP."""
        data = self.get_or_skip(path, desc)
        members = data.get("Members", [])
        return [m.get("@odata.id") for m in members if isinstance(m, dict) and m.get("@odata.id")]
