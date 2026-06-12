"""自我測試：啟動 mock BMC → 跑完整套件 → 斷言預期結果 → 驗證報告.

用法: python -m selftest.run_selftest
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mock_server.mock_redfish_server import (  # noqa: E402
    DEFAULT_PASSWORD, DEFAULT_USERNAME, make_server,
)
from redfish_tester.config import Config  # noqa: E402
from redfish_tester.models import ResultStatus  # noqa: E402
from redfish_tester.reporters import generate_reports  # noqa: E402
from redfish_tester.runner import Runner  # noqa: E402
import redfish_tester.tests  # noqa: F401, E402
from redfish_tester.tests import write_actions  # noqa: E402

# mock 立即完成狀態轉換，縮短輪詢間隔加速自測
write_actions.POLL_INTERVAL_S = 0.2


# mock 環境下每個測試 ID 的預期結果（未列出者預期 PASS）
EXPECTED_NON_PASS = {
    "MGR-007": ResultStatus.SKIP,   # quirk: no-virtualmedia
    "SVC-005": ResultStatus.SKIP,   # quirk: no-telemetry
    "SYS-013": ResultStatus.SKIP,   # mock 無 SimpleStorage
    "UPD-003": ResultStatus.SKIP,   # mock 無 SoftwareInventory
    "CHA-007": ResultStatus.SKIP,   # mock 無 ThermalSubsystem/PowerSubsystem
    "CHA-008": ResultStatus.SKIP,   # mock 無 Sensors 集合
}


def run() -> int:
    server = make_server(quirks={"no-virtualmedia", "no-telemetry"})
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"Mock BMC 啟動於 http://127.0.0.1:{port}")

    cfg = Config(
        host="127.0.0.1", port=port, scheme="http",
        username=DEFAULT_USERNAME, password=DEFAULT_PASSWORD,
        enable_write=True,  # 自測涵蓋寫入流程
        formats=["html", "xlsx", "json"],
    )

    failures: list[str] = []

    def on_done(result, i, total):
        print(f"[{i}/{total}] [{result.status.value:<5}] "
              f"{result.test_id:<12} {result.name}")

    runner = Runner(cfg, on_test_done=on_done)
    summary = runner.run()

    # ---- 斷言每個測試的預期狀態 ----
    for r in summary.results:
        expected = EXPECTED_NON_PASS.get(r.test_id, ResultStatus.PASS)
        if r.status is not expected:
            failures.append(
                f"{r.test_id} 預期 {expected.value}，實際 {r.status.value}: {r.message}")

    # ---- 產生並驗證報告 ----
    with tempfile.TemporaryDirectory() as tmp:
        paths = generate_reports(summary, tmp, cfg.formats)
        for path in paths:
            p = Path(path)
            if not p.exists() or p.stat().st_size == 0:
                failures.append(f"報告檔案異常: {path}")
        html_text = Path(paths[0]).read_text(encoding="utf-8")
        if "BMC Redfish API 測試報告" not in html_text:
            failures.append("HTML 報告缺少標題")
        if "PROTO-001" not in html_text:
            failures.append("HTML 報告缺少測試明細")
        data = json.loads(Path(paths[2]).read_text(encoding="utf-8"))
        if data["total"] != summary.total:
            failures.append("JSON 報告統計與執行結果不符")
        print(f"\n報告已驗證: {', '.join(Path(p).name for p in paths)}")

    server.shutdown()

    print("\n" + "=" * 60)
    counts = summary.counts
    print(f"執行 {summary.total} 項: PASS={counts['PASS']} FAIL={counts['FAIL']} "
          f"WARN={counts['WARN']} SKIP={counts['SKIP']} ERROR={counts['ERROR']}")
    if failures:
        print(f"\n自我測試失敗（{len(failures)} 項與預期不符）:")
        for failure in failures:
            print(f"  [X] {failure}")
        return 1
    print("\n自我測試全部通過 [OK]")
    return 0


if __name__ == "__main__":
    sys.exit(run())
