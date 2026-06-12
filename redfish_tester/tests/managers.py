"""MGR-*：Manager (BMC) 驗證."""

from ..models import Severity
from ..registry import TestContext, testcase
from ..validators import check_status_object, is_ipv4, is_iso8601, is_tz_offset


def _manager_uris(ctx: TestContext) -> list[str]:
    uris = ctx.cache.get("manager_uris")
    if uris is None:
        uris = ctx.collection_members("/redfish/v1/Managers", "Managers 集合")
        ctx.cache["manager_uris"] = uris
    if not uris:
        ctx.skip("Managers 集合為空")
    return uris


def _first_manager(ctx: TestContext) -> dict:
    uri = _manager_uris(ctx)[0]
    return ctx.get_or_fail(uri, "Manager")


@testcase("MGR-001", "Managers 集合存在", "Managers", Severity.CRITICAL, order=50)
def managers_collection(ctx: TestContext):
    data = ctx.get_or_fail("/redfish/v1/Managers", "Managers 集合")
    members = data.get("Members", [])
    ctx.expect(isinstance(members, list) and len(members) > 0,
               "Managers 集合為空（BMC 應註冊至少一個 Manager）")
    ctx.note(f"Manager 數量 = {len(members)}")


@testcase("MGR-002", "Manager 屬性與韌體版本", "Managers", Severity.HIGH, order=51)
def manager_props(ctx: TestContext):
    mgr = _first_manager(ctx)
    mtype = mgr.get("ManagerType")
    ctx.expect(mtype is not None, "Manager 缺少 ManagerType")
    fw = mgr.get("FirmwareVersion")
    ctx.expect(bool(fw), "Manager 未提供 FirmwareVersion")
    for problem in check_status_object(mgr.get("Status", {}), "Manager"):
        ctx.warn(problem)
    ctx.note(f"ManagerType = {mtype}, FirmwareVersion = {fw}")


@testcase("MGR-003", "NetworkProtocol 服務埠與安全性", "Managers", Severity.MEDIUM, order=52)
def network_protocol(ctx: TestContext):
    mgr = _first_manager(ctx)
    path = (mgr.get("NetworkProtocol") or {}).get("@odata.id")
    if not path:
        ctx.skip("Manager 未提供 NetworkProtocol 連結")
    np = ctx.get_or_skip(path, "NetworkProtocol")
    https = np.get("HTTPS", {})
    if https.get("ProtocolEnabled") is False:
        ctx.fail("HTTPS 服務被停用")
    enabled = []
    for proto in ("HTTP", "HTTPS", "SSH", "IPMI", "KVMIP", "SNMP", "NTP", "VirtualMedia"):
        entry = np.get(proto)
        if isinstance(entry, dict) and entry.get("ProtocolEnabled"):
            port = entry.get("Port", "?")
            enabled.append(f"{proto}:{port}")
    if (np.get("HTTP") or {}).get("ProtocolEnabled"):
        ctx.warn("HTTP（未加密）服務為啟用狀態，建議停用")
    ctx.note(f"啟用的服務: {', '.join(enabled) or '無'}")


@testcase("MGR-004", "Manager 網路介面 IPv4 格式", "Managers", Severity.MEDIUM, order=53)
def manager_ethernet(ctx: TestContext):
    mgr = _first_manager(ctx)
    path = (mgr.get("EthernetInterfaces") or {}).get("@odata.id")
    if not path:
        ctx.skip("Manager 未提供 EthernetInterfaces 連結")
    members = ctx.collection_members(path, "Manager EthernetInterfaces")
    if not members:
        ctx.skip("Manager EthernetInterfaces 集合為空")
    checked = 0
    for uri in members:
        nic = ctx.get_or_fail(uri, f"Manager NIC {uri}")
        for addr in nic.get("IPv4Addresses", []):
            ip = addr.get("Address")
            if not ip or ip == "0.0.0.0":
                continue
            checked += 1
            ctx.expect(is_ipv4(ip), f"IPv4 位址格式錯誤: {ip!r}")
            mask = addr.get("SubnetMask")
            if mask:
                ctx.expect(is_ipv4(mask), f"SubnetMask 格式錯誤: {mask!r}")
            gw = addr.get("Gateway")
            if gw and gw != "0.0.0.0":
                ctx.expect(is_ipv4(gw), f"Gateway 格式錯誤: {gw!r}")
    ctx.note(f"檢查 {checked} 組 IPv4 設定")


@testcase("MGR-005", "LogServices 集合存在", "Managers", Severity.MEDIUM, order=54)
def log_services(ctx: TestContext):
    mgr = _first_manager(ctx)
    path = (mgr.get("LogServices") or {}).get("@odata.id")
    if not path:
        ctx.skip("Manager 未提供 LogServices 連結")
    members = ctx.collection_members(path, "LogServices 集合")
    ctx.expect(len(members) > 0, "LogServices 集合為空")
    ctx.cache["log_service_uris"] = members
    ctx.note(f"日誌服務 {len(members)} 個")


@testcase("MGR-006", "事件記錄 (SEL) 條目可讀取", "Managers", Severity.MEDIUM, order=55)
def log_entries(ctx: TestContext):
    uris = ctx.cache.get("log_service_uris")
    if uris is None:
        mgr = _first_manager(ctx)
        path = (mgr.get("LogServices") or {}).get("@odata.id")
        if not path:
            ctx.skip("Manager 未提供 LogServices 連結")
        uris = ctx.collection_members(path, "LogServices 集合")
    if not uris:
        ctx.skip("無日誌服務可檢查")
    svc = ctx.get_or_fail(uris[0], "LogService")
    entries_path = (svc.get("Entries") or {}).get("@odata.id")
    if not entries_path:
        ctx.skip("LogService 未提供 Entries 連結")
    entries = ctx.get_or_skip(entries_path, "Log Entries")
    members = entries.get("Members", [])
    if not members:
        ctx.note("日誌為空（合法狀態）")
        return
    sample = members[:10]
    for entry in sample:
        if not isinstance(entry, dict):
            continue
        for prop in ("Created", "Severity", "Message"):
            if prop not in entry:
                ctx.warn(f"日誌條目 {entry.get('Id', '?')} 缺少 {prop}")
    ctx.note(f"日誌共 {len(members)} 條，抽查 {len(sample)} 條")


@testcase("MGR-007", "VirtualMedia 集合可讀取", "Managers", Severity.LOW, order=56)
def virtual_media(ctx: TestContext):
    mgr = _first_manager(ctx)
    path = (mgr.get("VirtualMedia") or {}).get("@odata.id")
    if not path:
        ctx.skip("Manager 未提供 VirtualMedia 連結")
    members = ctx.collection_members(path, "VirtualMedia 集合")
    for uri in members:
        ctx.get_or_fail(uri, f"VirtualMedia {uri}")
    ctx.note(f"虛擬媒體裝置 {len(members)} 個")


@testcase("MGR-008", "Console 能力資訊", "Managers", Severity.LOW, order=57)
def console_capabilities(ctx: TestContext):
    mgr = _first_manager(ctx)
    info = []
    for key in ("SerialConsole", "GraphicalConsole", "CommandShell"):
        entry = mgr.get(key)
        if isinstance(entry, dict):
            enabled = entry.get("ServiceEnabled")
            info.append(f"{key}={'啟用' if enabled else '停用'}")
    if not info:
        ctx.skip("Manager 未提供 Console 能力資訊")
    ctx.note("; ".join(info))


@testcase("MGR-009", "Manager DateTime 格式", "Managers", Severity.LOW, order=58)
def manager_datetime(ctx: TestContext):
    mgr = _first_manager(ctx)
    dt = mgr.get("DateTime")
    if dt is None:
        ctx.skip("Manager 未提供 DateTime")
    ctx.expect(is_iso8601(dt), f"DateTime 非 ISO8601 格式: {dt!r}")
    offset = mgr.get("DateTimeLocalOffset")
    if offset is not None and not is_tz_offset(offset):
        ctx.warn(f"DateTimeLocalOffset 格式錯誤（應為 ±HH:MM）: {offset!r}")
    ctx.note(f"BMC 時間 = {dt}")
