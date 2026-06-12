"""Excel 報告（openpyxl）：摘要 / 測試結果 / 證據 / 裝置資訊 四個工作表."""

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..models import ResultStatus, RunSummary

_STATUS_FILLS = {
    "PASS": PatternFill("solid", start_color="C6EFCE"),
    "FAIL": PatternFill("solid", start_color="FFC7CE"),
    "WARN": PatternFill("solid", start_color="FFEB9C"),
    "SKIP": PatternFill("solid", start_color="D9D9D9"),
    "ERROR": PatternFill("solid", start_color="F4B084"),
}
_HEADER_FILL = PatternFill("solid", start_color="305496")
_HEADER_FONT = Font(color="FFFFFF", bold=True)

_STATUS_LABELS = {
    "PASS": "通過", "FAIL": "失敗", "WARN": "警告",
    "SKIP": "略過", "ERROR": "錯誤",
}


def _style_header(ws, ncols: int):
    for col in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
    ws.freeze_panes = "A2"


def _autosize(ws, widths: dict[int, int]):
    for col, width in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = width


def write_excel(summary: RunSummary, path: str) -> None:
    wb = Workbook()

    # ---- 摘要 ----
    ws = wb.active
    ws.title = "摘要"
    rows = [
        ("測試目標", summary.host),
        ("工具版本", summary.tool_version),
        ("開始時間", summary.started_at),
        ("結束時間", summary.finished_at),
        ("總耗時（秒）", round(summary.duration_s, 1)),
        ("", ""),
        ("測試總數", summary.total),
    ]
    for status in ResultStatus:
        rows.append((f"{_STATUS_LABELS[status.value]} ({status.value})",
                     summary.count(status)))
    rows.append(("", ""))
    rows.append(("各類別統計", "通過/總數"))
    for category, results in summary.by_category().items():
        passed = sum(1 for r in results if r.status is ResultStatus.PASS)
        rows.append((category, f"{passed}/{len(results)}"))
    for label, value in rows:
        ws.append([label, value])
    for row in ws.iter_rows(min_col=1, max_col=1):
        row[0].font = Font(bold=True)
    _autosize(ws, {1: 28, 2: 30})

    # ---- 測試結果 ----
    ws = wb.create_sheet("測試結果")
    ws.append(["測試 ID", "名稱", "類別", "嚴重度", "結果", "訊息", "耗時（秒）", "時間"])
    _style_header(ws, 8)
    for r in summary.results:
        ws.append([r.test_id, r.name, r.category, r.severity.value,
                   r.status.value, r.message, round(r.duration_s, 2), r.timestamp])
        fill = _STATUS_FILLS.get(r.status.value)
        if fill:
            ws.cell(row=ws.max_row, column=5).fill = fill
        ws.cell(row=ws.max_row, column=6).alignment = Alignment(wrap_text=True)
    ws.auto_filter.ref = f"A1:H{ws.max_row}"
    _autosize(ws, {1: 12, 2: 38, 3: 12, 4: 10, 5: 9, 6: 70, 7: 11, 8: 20})

    # ---- 證據 ----
    ws = wb.create_sheet("證據")
    ws.append(["測試 ID", "方法", "URL", "HTTP 狀態", "耗時 (ms)", "回應內容（截斷）"])
    _style_header(ws, 6)
    for r in summary.results:
        for ev in r.evidence:
            snippet = (ev.response_snippet or "")[:1000]
            ws.append([r.test_id, ev.method, ev.url,
                       ev.status_code if ev.status_code is not None else "連線失敗",
                       round(ev.elapsed_ms, 1), snippet])
            ws.cell(row=ws.max_row, column=6).alignment = Alignment(wrap_text=True)
    _autosize(ws, {1: 12, 2: 8, 3: 55, 4: 10, 5: 10, 6: 80})

    # ---- 裝置資訊 ----
    ws = wb.create_sheet("裝置資訊")
    ws.append(["項目", "值"])
    _style_header(ws, 2)
    labels = {
        "ProductName": "產品名稱", "Manufacturer": "製造商", "Model": "型號",
        "SerialNumber": "序號", "BiosVersion": "BIOS 版本",
        "BmcFirmwareVersion": "BMC 韌體版本", "RedfishVersion": "Redfish 版本",
        "PowerState": "電源狀態",
    }
    for key, value in summary.device_info.items():
        ws.append([labels.get(key, key), str(value)])
    _autosize(ws, {1: 22, 2: 45})

    wb.save(path)
