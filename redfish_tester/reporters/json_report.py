"""JSON 報告：RunSummary 完整序列化."""

import json

from ..models import RunSummary


def write_json(summary: RunSummary, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(summary.to_dict(), fh, ensure_ascii=False, indent=2)
