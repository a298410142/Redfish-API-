"""共用格式/列舉驗證工具."""

from __future__ import annotations

import re

MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$")
IPV4_RE = re.compile(
    r"^((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)$"
)
UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
ISO8601_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})?$"
)
TZ_OFFSET_RE = re.compile(r"^[+-]\d{2}:\d{2}$")

VALID_HEALTH = {"OK", "Warning", "Critical"}
VALID_STATE = {
    "Enabled", "Disabled", "StandbyOffline", "StandbySpare", "InTest",
    "Starting", "Absent", "UnavailableOffline", "Deferring", "Quiesced",
    "Updating", "Qualified", "Degraded",
}
VALID_POWER_STATE = {"On", "Off", "PoweringOn", "PoweringOff", "Paused"}
VALID_CHASSIS_TYPE = {
    "Rack", "Blade", "Enclosure", "StandAlone", "RackMount", "Card",
    "Cartridge", "Row", "Pod", "Expansion", "Sidecar", "Zone", "Sled",
    "Shelf", "Drawer", "Module", "Component", "IPBasedDrive",
    "RackGroup", "StorageEnclosure", "ImmersionTank", "HeatExchanger",
    "PowerStrip", "Other",
}


def is_mac(value) -> bool:
    return isinstance(value, str) and bool(MAC_RE.match(value))


def is_ipv4(value) -> bool:
    return isinstance(value, str) and bool(IPV4_RE.match(value))


def is_uuid(value) -> bool:
    return isinstance(value, str) and bool(UUID_RE.match(value))


def is_redfish_version(value) -> bool:
    return isinstance(value, str) and bool(VERSION_RE.match(value))


def is_iso8601(value) -> bool:
    return isinstance(value, str) and bool(ISO8601_RE.match(value))


def is_tz_offset(value) -> bool:
    return isinstance(value, str) and bool(TZ_OFFSET_RE.match(value))


def check_status_object(status, where: str) -> list[str]:
    """檢查 Redfish Status 物件，回傳問題清單（空 = 正常）."""
    problems: list[str] = []
    if not isinstance(status, dict):
        return [f"{where}: Status 不是物件"]
    health = status.get("Health")
    if health is not None and health not in VALID_HEALTH:
        problems.append(f"{where}: Health 值不合法: {health!r}")
    state = status.get("State")
    if state is not None and state not in VALID_STATE:
        problems.append(f"{where}: State 值不合法: {state!r}")
    return problems
