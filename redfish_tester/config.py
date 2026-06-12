"""執行設定：JSON 設定檔 + CLI 覆寫."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from pathlib import Path


@dataclass
class Config:
    host: str = ""
    port: int = 443
    scheme: str = "https"
    username: str = ""
    password: str = ""
    auth: str = "auto"  # auto | session | basic
    verify_ssl: bool = False
    timeout: float = 15.0
    retries: int = 2

    categories: list[str] = field(default_factory=list)  # 空 = 全部唯讀類別
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    enable_write: bool = False
    write_groups: list[str] = field(default_factory=list)  # 空 + enable_write = 全部群組

    output_dir: str = "reports"
    formats: list[str] = field(default_factory=lambda: ["html", "xlsx"])

    crawl_depth: int = 10       # 0 = 不限制
    crawl_max_uris: int = 2000  # 0 = 不限制

    verbose: bool = False
    quiet: bool = False

    @property
    def base_url(self) -> str:
        default_port = 443 if self.scheme == "https" else 80
        if self.port == default_port:
            return f"{self.scheme}://{self.host}"
        return f"{self.scheme}://{self.host}:{self.port}"

    @classmethod
    def from_file(cls, path: str) -> "Config":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        cfg = cls()
        valid = {f.name for f in fields(cls)}
        for key, value in data.items():
            if key not in valid:
                raise ValueError(f"設定檔包含未知欄位: {key}")
            setattr(cfg, key, value)
        return cfg

    def merge_overrides(self, overrides: dict) -> None:
        """以非 None 的值覆寫（CLI > 設定檔）."""
        valid = {f.name for f in fields(self)}
        for key, value in overrides.items():
            if value is not None and key in valid:
                setattr(self, key, value)
