"""SYS-*：ComputerSystem 及子資源驗證."""

from ..models import Severity
from ..registry import TestContext, testcase
from ..validators import VALID_POWER_STATE, check_status_object, is_mac


def _system_uris(ctx: TestContext) -> list[str]:
    uris = ctx.cache.get("system_uris")
    if uris is None:
        uris = ctx.collection_members("/redfish/v1/Systems", "Systems 集合")
        ctx.cache["system_uris"] = uris
    if not uris:
        ctx.skip("Systems 集合為空")
    return uris


def _first_system(ctx: TestContext) -> dict:
    uri = _system_uris(ctx)[0]
    return ctx.get_or_fail(uri, "ComputerSystem")


@testcase("SYS-001", "Systems 集合存在且計數一致", "Systems", Severity.CRITICAL, order=20)
def systems_collection(ctx: TestContext):
    data = ctx.get_or_fail("/redfish/v1/Systems", "Systems 集合")
    members = data.get("Members")
    ctx.expect(isinstance(members, list), "Systems 集合缺少 Members 陣列")
    count = data.get("Members@odata.count")
    if count is not None:
        ctx.expect(count == len(members),
                   f"Members@odata.count ({count}) 與實際成員數 ({len(members)}) 不一致")
    ctx.note(f"系統數量 = {len(members)}")


@testcase("SYS-002", "ComputerSystem 必要屬性", "Systems", Severity.HIGH, order=21)
def system_required_props(ctx: TestContext):
    sys0 = _first_system(ctx)
    for prop in ("@odata.id", "@odata.type", "Id", "Name", "SystemType"):
        ctx.expect(prop in sys0, f"ComputerSystem 缺少必要屬性 {prop}")
    status = sys0.get("Status")
    ctx.expect(status is not None, "ComputerSystem 缺少 Status")
    for problem in check_status_object(status, "ComputerSystem"):
        ctx.fail(problem)


@testcase("SYS-003", "系統盤點屬性（製造商/型號/序號/BIOS）", "Systems", Severity.MEDIUM, order=22)
def system_inventory_props(ctx: TestContext):
    sys0 = _first_system(ctx)
    found = []
    for prop in ("Manufacturer", "Model", "SerialNumber", "BiosVersion"):
        value = sys0.get(prop)
        if not value:
            ctx.warn(f"未提供 {prop}")
        else:
            found.append(f"{prop}={value}")
    if found:
        ctx.note("; ".join(found))


@testcase("SYS-004", "PowerState 為合法列舉值", "Systems", Severity.HIGH, order=23)
def power_state(ctx: TestContext):
    sys0 = _first_system(ctx)
    state = sys0.get("PowerState")
    ctx.expect(state is not None, "ComputerSystem 缺少 PowerState")
    ctx.expect(state in VALID_POWER_STATE,
               f"PowerState 值不合法: {state!r}（合法值: {sorted(VALID_POWER_STATE)}）")
    ctx.note(f"PowerState = {state}")


@testcase("SYS-005", "Boot override 設定值合法", "Systems", Severity.MEDIUM, order=24)
def boot_override(ctx: TestContext):
    sys0 = _first_system(ctx)
    boot = sys0.get("Boot")
    if not isinstance(boot, dict):
        ctx.skip("ComputerSystem 未提供 Boot 物件")
    target = boot.get("BootSourceOverrideTarget")
    allowed = boot.get("BootSourceOverrideTarget@Redfish.AllowableValues")
    if target is None:
        ctx.skip("未提供 BootSourceOverrideTarget")
    if isinstance(allowed, list) and allowed:
        ctx.expect(target in allowed,
                   f"BootSourceOverrideTarget ({target!r}) 不在 AllowableValues {allowed} 中")
        ctx.note(f"Boot override = {target}, 可用值 = {allowed}")
    else:
        ctx.warn("未提供 BootSourceOverrideTarget@Redfish.AllowableValues")


@testcase("SYS-006", "Processors 集合與屬性", "Systems", Severity.MEDIUM, order=25)
def processors(ctx: TestContext):
    sys0 = _first_system(ctx)
    path = (sys0.get("Processors") or {}).get("@odata.id")
    if not path:
        ctx.skip("ComputerSystem 未提供 Processors 連結")
    members = ctx.collection_members(path, "Processors 集合")
    if not members:
        ctx.skip("Processors 集合為空")
    cpu_count = 0
    for uri in members:
        cpu = ctx.get_or_fail(uri, f"Processor {uri}")
        status = cpu.get("Status", {})
        if status.get("State") == "Absent":
            continue
        cpu_count += 1
        for problem in check_status_object(status, f"Processor {cpu.get('Id', uri)}"):
            ctx.warn(problem)
        cores = cpu.get("TotalCores")
        if cores is not None and (not isinstance(cores, int) or cores <= 0):
            ctx.fail(f"Processor {cpu.get('Id', uri)} TotalCores 不合法: {cores!r}")
    ctx.cache["processor_count"] = cpu_count
    ctx.note(f"處理器數量 = {cpu_count}")


@testcase("SYS-007", "ProcessorSummary 與集合一致", "Systems", Severity.LOW, order=26)
def processor_summary(ctx: TestContext):
    sys0 = _first_system(ctx)
    summary = sys0.get("ProcessorSummary")
    if not isinstance(summary, dict) or summary.get("Count") is None:
        ctx.skip("未提供 ProcessorSummary.Count")
    count = summary["Count"]
    actual = ctx.cache.get("processor_count")
    if actual is None:
        path = (sys0.get("Processors") or {}).get("@odata.id")
        if not path:
            ctx.skip("無 Processors 集合可比對")
        actual = len(ctx.collection_members(path))
    if count != actual:
        ctx.warn(f"ProcessorSummary.Count ({count}) 與集合內非 Absent 成員數 ({actual}) 不一致")
    else:
        ctx.note(f"ProcessorSummary.Count = {count}")


@testcase("SYS-008", "Memory 集合與 DIMM 屬性", "Systems", Severity.MEDIUM, order=27)
def memory(ctx: TestContext):
    sys0 = _first_system(ctx)
    path = (sys0.get("Memory") or {}).get("@odata.id")
    if not path:
        ctx.skip("ComputerSystem 未提供 Memory 連結")
    members = ctx.collection_members(path, "Memory 集合")
    if not members:
        ctx.skip("Memory 集合為空")
    total_mib = 0
    present = 0
    for uri in members:
        dimm = ctx.get_or_fail(uri, f"Memory {uri}")
        status = dimm.get("Status", {})
        if status.get("State") == "Absent":
            continue
        present += 1
        cap = dimm.get("CapacityMiB")
        ctx.expect(isinstance(cap, (int, float)) and cap > 0,
                   f"Memory {dimm.get('Id', uri)} CapacityMiB 不合法: {cap!r}")
        total_mib += cap
        for problem in check_status_object(status, f"Memory {dimm.get('Id', uri)}"):
            ctx.warn(problem)
    ctx.cache["memory_total_mib"] = total_mib
    ctx.note(f"DIMM {present} 條，總容量 {total_mib} MiB")


@testcase("SYS-009", "MemorySummary 與 DIMM 容量一致", "Systems", Severity.LOW, order=28)
def memory_summary(ctx: TestContext):
    sys0 = _first_system(ctx)
    summary = sys0.get("MemorySummary")
    if not isinstance(summary, dict) or summary.get("TotalSystemMemoryGiB") is None:
        ctx.skip("未提供 MemorySummary.TotalSystemMemoryGiB")
    reported_gib = summary["TotalSystemMemoryGiB"]
    total_mib = ctx.cache.get("memory_total_mib")
    if total_mib is None:
        ctx.skip("無 DIMM 容量資料可比對（SYS-008 未執行或被略過）")
    actual_gib = total_mib / 1024
    # 容許 GiB/GB 換算與保留記憶體造成的差異（10% 或 4 GiB）
    tolerance = max(actual_gib * 0.10, 4)
    if abs(reported_gib - actual_gib) > tolerance:
        ctx.warn(f"MemorySummary 回報 {reported_gib} GiB，DIMM 加總約 {actual_gib:.1f} GiB，差異過大")
    else:
        ctx.note(f"MemorySummary = {reported_gib} GiB")


@testcase("SYS-010", "Storage 控制器與磁碟", "Systems", Severity.MEDIUM, order=29)
def storage(ctx: TestContext):
    sys0 = _first_system(ctx)
    path = (sys0.get("Storage") or {}).get("@odata.id")
    if not path:
        ctx.skip("ComputerSystem 未提供 Storage 連結")
    members = ctx.collection_members(path, "Storage 集合")
    if not members:
        ctx.skip("Storage 集合為空")
    drives_total = 0
    for uri in members:
        stor = ctx.get_or_fail(uri, f"Storage {uri}")
        for drive_ref in stor.get("Drives", []):
            drive_uri = drive_ref.get("@odata.id") if isinstance(drive_ref, dict) else None
            if not drive_uri:
                continue
            drive = ctx.get_or_fail(drive_uri, f"Drive {drive_uri}")
            drives_total += 1
            cap = drive.get("CapacityBytes")
            if cap is not None and (not isinstance(cap, (int, float)) or cap < 0):
                ctx.fail(f"Drive {drive.get('Id', drive_uri)} CapacityBytes 不合法: {cap!r}")
            for problem in check_status_object(
                    drive.get("Status", {}), f"Drive {drive.get('Id', drive_uri)}"):
                ctx.warn(problem)
    ctx.note(f"Storage 控制器 {len(members)} 個，磁碟 {drives_total} 顆")


@testcase("SYS-011", "EthernetInterfaces MAC 格式", "Systems", Severity.MEDIUM, order=30)
def ethernet_interfaces(ctx: TestContext):
    sys0 = _first_system(ctx)
    path = (sys0.get("EthernetInterfaces") or {}).get("@odata.id")
    if not path:
        ctx.skip("ComputerSystem 未提供 EthernetInterfaces 連結")
    members = ctx.collection_members(path, "EthernetInterfaces 集合")
    if not members:
        ctx.skip("EthernetInterfaces 集合為空")
    for uri in members:
        nic = ctx.get_or_fail(uri, f"EthernetInterface {uri}")
        mac = nic.get("MACAddress") or nic.get("PermanentMACAddress")
        if mac is None:
            ctx.warn(f"NIC {nic.get('Id', uri)} 未提供 MACAddress")
        else:
            ctx.expect(is_mac(mac),
                       f"NIC {nic.get('Id', uri)} MAC 格式錯誤: {mac!r}")
    ctx.note(f"網路介面 {len(members)} 個")


@testcase("SYS-012", "Reset action 提供 AllowableValues", "Systems", Severity.MEDIUM, order=31)
def reset_action(ctx: TestContext):
    sys0 = _first_system(ctx)
    actions = sys0.get("Actions", {})
    reset = actions.get("#ComputerSystem.Reset")
    if not isinstance(reset, dict):
        ctx.skip("ComputerSystem 未提供 #ComputerSystem.Reset action")
    ctx.expect("target" in reset, "#ComputerSystem.Reset 缺少 target")
    allowed = reset.get("ResetType@Redfish.AllowableValues")
    if not allowed:
        ctx.warn("Reset action 未提供 ResetType@Redfish.AllowableValues")
    else:
        ctx.note(f"ResetType 可用值: {allowed}")
        ctx.cache["system_reset_target"] = reset["target"]
        ctx.cache["system_reset_allowed"] = allowed


@testcase("SYS-013", "SimpleStorage 可讀取", "Systems", Severity.LOW, order=32)
def simple_storage(ctx: TestContext):
    sys0 = _first_system(ctx)
    path = (sys0.get("SimpleStorage") or {}).get("@odata.id")
    if not path:
        ctx.skip("ComputerSystem 未提供 SimpleStorage 連結")
    members = ctx.collection_members(path, "SimpleStorage 集合")
    for uri in members:
        ctx.get_or_fail(uri, f"SimpleStorage {uri}")
    ctx.note(f"SimpleStorage 成員 {len(members)} 個")
