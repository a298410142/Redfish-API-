"""報告產生器：依格式分派."""

from pathlib import Path

from ..models import RunSummary
from .excel_report import write_excel
from .html_report import write_html
from .json_report import write_json

_WRITERS = {
    "json": ("report.json", write_json),
    "xlsx": ("report.xlsx", write_excel),
    "html": ("report.html", write_html),
}


def generate_reports(summary: RunSummary, output_dir: str,
                     formats: list[str]) -> list[str]:
    """產生指定格式的報告，回傳輸出檔路徑清單."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for fmt in formats:
        fmt = fmt.lower().strip()
        if fmt not in _WRITERS:
            raise ValueError(f"不支援的報告格式: {fmt}（可用: {', '.join(_WRITERS)}）")
        filename, writer = _WRITERS[fmt]
        path = out / filename
        writer(summary, str(path))
        paths.append(str(path))
    return paths
