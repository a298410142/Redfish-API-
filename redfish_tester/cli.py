"""CLI 進入點：參數解析、執行、報告輸出."""

from __future__ import annotations

import argparse
import getpass
import sys
from datetime import datetime
from pathlib import Path

from . import __version__
from .config import Config
from .models import ResultStatus, TestResult
from .registry import CATEGORIES, REGISTRY, WRITE_GROUPS
from .reporters import generate_reports
from .runner import Runner, select_tests
from . import tests  # noqa: F401  匯入以註冊全部測試

_STATUS_MARKS = {
    "PASS": "\033[32m[PASS]\033[0m", "FAIL": "\033[31m[FAIL]\033[0m",
    "WARN": "\033[33m[WARN]\033[0m", "SKIP": "\033[90m[SKIP]\033[0m",
    "ERROR": "\033[35m[ERR ]\033[0m",
}
_STATUS_MARKS_PLAIN = {
    "PASS": "[PASS]", "FAIL": "[FAIL]", "WARN": "[WARN]",
    "SKIP": "[SKIP]", "ERROR": "[ERR ]",
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="redfish-tester",
        description="BMC Redfish API 自動化測試工具",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    conn = p.add_argument_group("連線設定")
    conn.add_argument("--host", help="BMC IP 或主機名稱")
    conn.add_argument("--port", type=int, default=None, help="連接埠（預設 443）")
    conn.add_argument("--scheme", choices=["https", "http"], default=None,
                      help="通訊協定（預設 https）")
    conn.add_argument("--user", dest="username", help="BMC 帳號")
    conn.add_argument("--password", help="BMC 密碼（省略則互動輸入）")
    conn.add_argument("--auth", choices=["auto", "session", "basic"], default=None,
                      help="認證模式（預設 auto）")
    conn.add_argument("--verify-ssl", action="store_true", default=None,
                      help="驗證 SSL 憑證（BMC 多為自簽憑證，預設不驗證）")
    conn.add_argument("--timeout", type=float, default=None, help="請求逾時秒數（預設 15）")
    conn.add_argument("--retries", type=int, default=None,
                      help="連線錯誤重試次數（預設 2）")

    sel = p.add_argument_group("測試選擇")
    sel.add_argument("--categories", help=f"測試類別（逗號分隔；可用: {','.join(CATEGORIES)}）")
    sel.add_argument("--include", help="只執行指定測試 ID（逗號分隔）")
    sel.add_argument("--exclude", help="排除指定測試 ID（逗號分隔）")
    sel.add_argument("--enable-write", action="store_true", default=None,
                     help="啟用會改變 BMC 狀態的寫入測試（請勿對生產機器使用）")
    sel.add_argument("--write-groups",
                     help=f"啟用的寫入測試群組（逗號分隔；可用: {','.join(WRITE_GROUPS)}；"
                          f"未指定則全部）")
    sel.add_argument("--crawl-depth", type=int, default=None,
                     help="連結爬蟲深度上限，0=不限制（預設 10）")
    sel.add_argument("--crawl-max-uris", type=int, default=None,
                     help="連結爬蟲 URI 數量上限，0=不限制（預設 2000）")

    out = p.add_argument_group("輸出設定")
    out.add_argument("--config", help="JSON 設定檔路徑（CLI 參數優先）")
    out.add_argument("--output-dir", help="報告輸出目錄（預設 reports/<host>_<時間>）")
    out.add_argument("--formats", help="報告格式（逗號分隔: html,xlsx,json；預設 html,xlsx）")
    out.add_argument("--list", action="store_true", help="列出全部測試項目後結束")
    out.add_argument("--quiet", action="store_true", default=None, help="只輸出摘要")
    out.add_argument("--verbose", action="store_true", default=None, help="顯示詳細訊息")
    return p


def _split(value: str | None) -> list[str] | None:
    if value is None:
        return None
    return [v.strip() for v in value.split(",") if v.strip()]


def build_config(args: argparse.Namespace) -> Config:
    cfg = Config.from_file(args.config) if args.config else Config()
    cfg.merge_overrides({
        "host": args.host, "port": args.port, "scheme": args.scheme,
        "username": args.username, "password": args.password,
        "auth": args.auth, "verify_ssl": args.verify_ssl,
        "timeout": args.timeout, "retries": args.retries,
        "categories": _split(args.categories),
        "include": _split(args.include), "exclude": _split(args.exclude),
        "enable_write": args.enable_write,
        "write_groups": _split(args.write_groups),
        "crawl_depth": args.crawl_depth, "crawl_max_uris": args.crawl_max_uris,
        "output_dir": args.output_dir, "formats": _split(args.formats),
        "quiet": args.quiet, "verbose": args.verbose,
    })
    return cfg


def list_tests() -> None:
    print(f"共 {len(REGISTRY)} 項測試：\n")
    current = None
    cat_order = {name: i for i, name in enumerate(CATEGORIES)}
    for case in sorted(REGISTRY.values(),
                       key=lambda c: (cat_order.get(c.category, 99), c.order)):
        if case.category != current:
            current = case.category
            print(f"== {current} ==")
        write_mark = f"  [寫入:{case.write_group}]" if case.writes else ""
        print(f"  {case.test_id:<12} {case.name}{write_mark}")
    print()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list:
        list_tests()
        return 0

    cfg = build_config(args)
    if not cfg.host:
        parser.error("必須指定 --host（或在設定檔中提供 host）")
    if not cfg.username:
        parser.error("必須指定 --user（或在設定檔中提供 username）")
    if not cfg.password:
        cfg.password = getpass.getpass(f"請輸入 {cfg.username}@{cfg.host} 的密碼: ")

    if not args.output_dir and not (args.config and cfg.output_dir != "reports"):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        cfg.output_dir = str(Path("reports") / f"{cfg.host}_{stamp}")

    use_color = sys.stdout.isatty()
    marks = _STATUS_MARKS if use_color else _STATUS_MARKS_PLAIN

    selected = select_tests(cfg)
    if not selected:
        print("沒有符合條件的測試項目", file=sys.stderr)
        return 2

    if cfg.enable_write and not cfg.quiet:
        groups = ",".join(cfg.write_groups) if cfg.write_groups else "全部"
        print(f"[警告] 已啟用寫入測試（群組: {groups}）——這會改變 BMC / 系統狀態！\n")

    if not cfg.quiet:
        print(f"目標: {cfg.base_url}（{len(selected)} 項測試）\n")

    def on_done(result: TestResult, i: int, total: int):
        if cfg.quiet:
            return
        mark = marks[result.status.value]
        line = f"{mark} {result.test_id:<12} ({result.duration_s:.2f}s) {result.name}"
        if cfg.verbose and result.message and result.message != "通過":
            line += f"\n        {result.message}"
        elif result.status in (ResultStatus.FAIL, ResultStatus.ERROR) and result.message:
            first = result.message.splitlines()[0]
            line += f"\n        {first}"
        print(f"[{i}/{total}] {line}", flush=True)

    runner = Runner(cfg, on_test_done=on_done)
    try:
        summary = runner.run()
    except KeyboardInterrupt:
        print("\n使用者中斷執行", file=sys.stderr)
        return 130

    counts = summary.counts
    print("\n" + "=" * 64)
    print(f"  總計 {summary.total} 項｜通過 {counts['PASS']}｜失敗 {counts['FAIL']}｜"
          f"警告 {counts['WARN']}｜略過 {counts['SKIP']}｜錯誤 {counts['ERROR']}")
    print(f"  耗時 {summary.duration_s:.1f} 秒")
    print("=" * 64)

    try:
        paths = generate_reports(summary, cfg.output_dir, cfg.formats)
        print("\n報告已產生:")
        for path in paths:
            print(f"  {path}")
    except Exception as exc:
        print(f"\n報告產生失敗: {exc}", file=sys.stderr)
        return 3

    return 1 if summary.has_failures else 0
