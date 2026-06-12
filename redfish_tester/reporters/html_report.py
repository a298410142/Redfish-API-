"""HTML 報告：單一自包含檔案（inline CSS/JS/SVG，無外部資源）."""

import html
import math
from string import Template

from ..models import ResultStatus, RunSummary

_STATUS_COLORS = {
    "PASS": "#2e9e5b", "FAIL": "#d6394a", "WARN": "#e8a013",
    "SKIP": "#9aa0a6", "ERROR": "#c2571a",
}
_STATUS_LABELS = {
    "PASS": "通過", "FAIL": "失敗", "WARN": "警告",
    "SKIP": "略過", "ERROR": "錯誤",
}

_DEVICE_LABELS = {
    "ProductName": "產品名稱", "Manufacturer": "製造商", "Model": "型號",
    "SerialNumber": "序號", "BiosVersion": "BIOS 版本",
    "BmcFirmwareVersion": "BMC 韌體版本", "RedfishVersion": "Redfish 版本",
    "PowerState": "電源狀態",
}

_PAGE = Template("""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Redfish 測試報告 - $host</title>
<style>
:root { font-family: "Segoe UI", "Microsoft JhengHei", sans-serif; }
* { box-sizing: border-box; }
body { margin: 0; background: #f2f4f7; color: #1f2329; }
header { background: #1d3557; color: #fff; padding: 22px 32px; }
header h1 { margin: 0 0 6px; font-size: 22px; }
header .meta { font-size: 13px; opacity: .85; }
main { max-width: 1180px; margin: 0 auto; padding: 24px 32px 60px; }
section { background: #fff; border-radius: 10px; padding: 20px 24px;
          margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,.08); }
h2 { font-size: 16px; margin: 0 0 14px; }
.summary-flex { display: flex; gap: 28px; flex-wrap: wrap; align-items: center; }
.cards { display: flex; gap: 12px; flex-wrap: wrap; }
.card { min-width: 96px; padding: 12px 16px; border-radius: 8px; color: #fff;
        text-align: center; }
.card .num { font-size: 26px; font-weight: 700; }
.card .lbl { font-size: 12px; opacity: .9; }
.device-table td { padding: 3px 14px 3px 0; font-size: 13px; }
.device-table td:first-child { color: #5f6368; white-space: nowrap; }
.catbar { margin: 6px 0; font-size: 13px; }
.catbar .name { display: inline-block; width: 110px; }
.catbar .bar { display: inline-flex; width: calc(100% - 200px); height: 16px;
               border-radius: 4px; overflow: hidden; vertical-align: middle;
               background: #e8eaed; }
.catbar .seg { height: 100%; }
.catbar .nums { display: inline-block; width: 70px; text-align: right;
                color: #5f6368; }
.filters { margin-bottom: 12px; }
.filters button { border: 1px solid #cdd3da; background: #fff; padding: 5px 14px;
  border-radius: 16px; margin-right: 6px; cursor: pointer; font-size: 13px; }
.filters button.active { background: #1d3557; color: #fff; border-color: #1d3557; }
table.results { width: 100%; border-collapse: collapse; font-size: 13px; }
table.results th { text-align: left; padding: 8px 10px; background: #f5f6f8;
  border-bottom: 2px solid #dadce0; white-space: nowrap; }
table.results td { padding: 8px 10px; border-bottom: 1px solid #eceef1;
  vertical-align: top; }
tr.row { cursor: pointer; }
tr.row:hover { background: #f8f9fb; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 12px;
  color: #fff; font-size: 12px; font-weight: 600; }
tr.detail { display: none; }
tr.detail.open { display: table-row; }
tr.detail td { background: #fafbfc; }
.evidence { margin: 6px 0; border-left: 3px solid #cdd3da; padding: 6px 12px; }
.evidence .reqline { font-family: Consolas, monospace; font-size: 12px;
  margin-bottom: 4px; }
.evidence pre { background: #21252b; color: #d7dae0; padding: 10px;
  border-radius: 6px; font-size: 11px; max-height: 260px; overflow: auto;
  white-space: pre-wrap; word-break: break-all; margin: 4px 0; }
.msg { white-space: pre-wrap; word-break: break-word; }
footer { text-align: center; color: #9aa0a6; font-size: 12px; padding: 18px; }
.donut-wrap { text-align: center; }
.donut-wrap .total { font-size: 13px; color: #5f6368; margin-top: 4px; }
</style>
</head>
<body>
<header>
  <h1>BMC Redfish API 測試報告</h1>
  <div class="meta">目標主機：$host ｜ 開始：$started ｜ 結束：$finished ｜
    耗時：$duration 秒 ｜ 工具版本：$version</div>
</header>
<main>
<section>
  <h2>結果摘要</h2>
  <div class="summary-flex">
    <div class="donut-wrap">$donut<div class="total">共 $total 項測試</div></div>
    <div class="cards">$cards</div>
  </div>
</section>
<section>
  <h2>裝置資訊</h2>
  <table class="device-table">$device_rows</table>
</section>
<section>
  <h2>各類別結果</h2>
  $category_bars
</section>
<section>
  <h2>測試結果明細（點擊列展開請求證據）</h2>
  <div class="filters" id="statusFilters">
    <button data-f="ALL" class="active">全部</button>$filter_buttons
  </div>
  <table class="results">
    <thead><tr><th>測試 ID</th><th>名稱</th><th>類別</th><th>嚴重度</th>
      <th>結果</th><th>訊息</th><th>耗時</th></tr></thead>
    <tbody>$result_rows</tbody>
  </table>
</section>
</main>
<footer>由 Redfish Tester $version 產生</footer>
<script>
document.querySelectorAll("tr.row").forEach(function (tr) {
  tr.addEventListener("click", function () {
    var d = document.getElementById("d-" + tr.dataset.id);
    if (d) d.classList.toggle("open");
  });
});
var btns = document.querySelectorAll("#statusFilters button");
btns.forEach(function (btn) {
  btn.addEventListener("click", function () {
    btns.forEach(function (b) { b.classList.remove("active"); });
    btn.classList.add("active");
    var f = btn.dataset.f;
    document.querySelectorAll("tr.row").forEach(function (tr) {
      var show = (f === "ALL" || tr.dataset.status === f);
      tr.style.display = show ? "" : "none";
      var d = document.getElementById("d-" + tr.dataset.id);
      if (d && !show) d.classList.remove("open");
    });
  });
});
</script>
</body>
</html>
""")


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _donut_svg(summary: RunSummary) -> str:
    """以 SVG stroke-dasharray 畫圓環圖."""
    size, stroke = 150, 24
    radius = (size - stroke) / 2
    circumference = 2 * math.pi * radius
    total = summary.total or 1
    parts = []
    offset = 0.0
    for status in ResultStatus:
        count = summary.count(status)
        if count == 0:
            continue
        frac = count / total
        dash = frac * circumference
        parts.append(
            f'<circle r="{radius}" cx="{size/2}" cy="{size/2}" fill="none" '
            f'stroke="{_STATUS_COLORS[status.value]}" stroke-width="{stroke}" '
            f'stroke-dasharray="{dash:.2f} {circumference - dash:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {size/2} {size/2})"/>')
        offset += dash
    passed = summary.count(ResultStatus.PASS)
    rate = f"{passed / total * 100:.0f}%"
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
            + "".join(parts)
            + f'<text x="{size/2}" y="{size/2 - 2}" text-anchor="middle" '
              f'font-size="24" font-weight="700" fill="#1f2329">{rate}</text>'
              f'<text x="{size/2}" y="{size/2 + 18}" text-anchor="middle" '
              f'font-size="11" fill="#5f6368">通過率</text></svg>')


def _cards(summary: RunSummary) -> str:
    out = []
    for status in ResultStatus:
        out.append(
            f'<div class="card" style="background:{_STATUS_COLORS[status.value]}">'
            f'<div class="num">{summary.count(status)}</div>'
            f'<div class="lbl">{_STATUS_LABELS[status.value]} {status.value}</div></div>')
    return "".join(out)


def _device_rows(summary: RunSummary) -> str:
    rows = []
    for key, value in summary.device_info.items():
        if value in ("", None):
            continue
        rows.append(f"<tr><td>{_esc(_DEVICE_LABELS.get(key, key))}</td>"
                    f"<td>{_esc(value)}</td></tr>")
    return "".join(rows) or "<tr><td>（無資料）</td><td></td></tr>"


def _category_bars(summary: RunSummary) -> str:
    out = []
    for category, results in summary.by_category().items():
        total = len(results)
        segs = []
        for status in ResultStatus:
            count = sum(1 for r in results if r.status is status)
            if count == 0:
                continue
            width = count / total * 100
            segs.append(f'<span class="seg" style="width:{width:.1f}%;'
                        f'background:{_STATUS_COLORS[status.value]}" '
                        f'title="{_STATUS_LABELS[status.value]} {count}"></span>')
        passed = sum(1 for r in results if r.status is ResultStatus.PASS)
        out.append(f'<div class="catbar"><span class="name">{_esc(category)}</span>'
                   f'<span class="bar">{"".join(segs)}</span>'
                   f'<span class="nums">{passed}/{total}</span></div>')
    return "".join(out)


def _filter_buttons(summary: RunSummary) -> str:
    out = []
    for status in ResultStatus:
        count = summary.count(status)
        out.append(f'<button data-f="{status.value}">'
                   f'{_STATUS_LABELS[status.value]} ({count})</button>')
    return "".join(out)


def _result_rows(summary: RunSummary) -> str:
    rows = []
    for i, r in enumerate(summary.results):
        color = _STATUS_COLORS[r.status.value]
        rows.append(
            f'<tr class="row" data-id="{i}" data-status="{r.status.value}">'
            f'<td>{_esc(r.test_id)}</td><td>{_esc(r.name)}</td>'
            f'<td>{_esc(r.category)}</td><td>{_esc(r.severity.value)}</td>'
            f'<td><span class="badge" style="background:{color}">'
            f'{r.status.value}</span></td>'
            f'<td class="msg">{_esc(r.message)}</td>'
            f'<td>{r.duration_s:.2f}s</td></tr>')
        evidence_html = []
        for ev in r.evidence:
            status_str = ev.status_code if ev.status_code is not None else "連線失敗"
            block = (f'<div class="evidence"><div class="reqline">'
                     f'{_esc(ev.method)} {_esc(ev.url)} → {status_str}'
                     f'（{ev.elapsed_ms:.0f} ms）</div>')
            if ev.request_body:
                block += f"<pre>Request: {_esc(ev.request_body)}</pre>"
            if ev.response_snippet:
                block += f"<pre>{_esc(ev.response_snippet)}</pre>"
            block += "</div>"
            evidence_html.append(block)
        detail = "".join(evidence_html) or "（此測試無 HTTP 請求紀錄）"
        rows.append(f'<tr class="detail" id="d-{i}"><td colspan="7">{detail}</td></tr>')
    return "".join(rows)


def write_html(summary: RunSummary, path: str) -> None:
    page = _PAGE.substitute(
        host=_esc(summary.host),
        started=_esc(summary.started_at),
        finished=_esc(summary.finished_at),
        duration=f"{summary.duration_s:.1f}",
        version=_esc(summary.tool_version),
        total=summary.total,
        donut=_donut_svg(summary),
        cards=_cards(summary),
        device_rows=_device_rows(summary),
        category_bars=_category_bars(summary),
        filter_buttons=_filter_buttons(summary),
        result_rows=_result_rows(summary),
    )
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(page)
