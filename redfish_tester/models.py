"""核心資料模型：測試結果、證據、執行摘要."""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from enum import Enum


class ResultStatus(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARN = "WARN"
    SKIP = "SKIP"
    ERROR = "ERROR"


class Severity(Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


# 回應內容截斷上限（避免證據過大）
RESPONSE_SNIPPET_LIMIT = 4096


@dataclass
class Evidence:
    """單一 HTTP 請求/回應紀錄."""

    method: str
    url: str
    status_code: int | None
    request_body: str | None = None
    response_snippet: str = ""
    elapsed_ms: float = 0.0

    def to_dict(self) -> dict:
        return {
            "method": self.method,
            "url": self.url,
            "status_code": self.status_code,
            "request_body": self.request_body,
            "response_snippet": self.response_snippet,
            "elapsed_ms": round(self.elapsed_ms, 1),
        }


@dataclass
class TestResult:
    test_id: str
    name: str
    category: str
    severity: Severity
    status: ResultStatus
    message: str = ""
    duration_s: float = 0.0
    evidence: list[Evidence] = field(default_factory=list)
    timestamp: str = ""

    def to_dict(self) -> dict:
        return {
            "test_id": self.test_id,
            "name": self.name,
            "category": self.category,
            "severity": self.severity.value,
            "status": self.status.value,
            "message": self.message,
            "duration_s": round(self.duration_s, 3),
            "timestamp": self.timestamp,
            "evidence": [e.to_dict() for e in self.evidence],
        }


@dataclass
class RunSummary:
    """一次完整測試執行的彙總."""

    host: str = ""
    tool_version: str = ""
    started_at: str = ""
    finished_at: str = ""
    duration_s: float = 0.0
    device_info: dict = field(default_factory=dict)
    results: list[TestResult] = field(default_factory=list)

    def count(self, status: ResultStatus) -> int:
        return sum(1 for r in self.results if r.status is status)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def counts(self) -> dict[str, int]:
        return {s.value: self.count(s) for s in ResultStatus}

    @property
    def has_failures(self) -> bool:
        return any(r.status in (ResultStatus.FAIL, ResultStatus.ERROR) for r in self.results)

    def by_category(self) -> dict[str, list[TestResult]]:
        out: dict[str, list[TestResult]] = {}
        for r in self.results:
            out.setdefault(r.category, []).append(r)
        return out

    def to_dict(self) -> dict:
        return {
            "host": self.host,
            "tool_version": self.tool_version,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_s": round(self.duration_s, 1),
            "counts": self.counts,
            "total": self.total,
            "device_info": self.device_info,
            "results": [r.to_dict() for r in self.results],
        }


def now_iso() -> str:
    return _dt.datetime.now().replace(microsecond=0).isoformat()
