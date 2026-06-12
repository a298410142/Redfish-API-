"""UPD-*：UpdateService 與韌體清單驗證."""

from ..models import Severity
from ..registry import TestContext, testcase


@testcase("UPD-001", "UpdateService 存在且啟用", "Update", Severity.MEDIUM, order=60)
def update_service(ctx: TestContext):
    svc = ctx.get_or_skip("/redfish/v1/UpdateService", "UpdateService")
    enabled = svc.get("ServiceEnabled")
    if enabled is False:
        ctx.warn("UpdateService.ServiceEnabled 為 false")
    ctx.cache["update_service"] = svc


@testcase("UPD-002", "FirmwareInventory 韌體版本清單", "Update", Severity.MEDIUM, order=61)
def firmware_inventory(ctx: TestContext):
    svc = ctx.cache.get("update_service") or ctx.get_or_skip(
        "/redfish/v1/UpdateService", "UpdateService")
    path = (svc.get("FirmwareInventory") or {}).get("@odata.id")
    if not path:
        ctx.skip("UpdateService 未提供 FirmwareInventory 連結")
    members = ctx.collection_members(path, "FirmwareInventory 集合")
    if not members:
        ctx.skip("FirmwareInventory 集合為空")
    inventory = []
    for uri in members:
        item = ctx.get_or_fail(uri, f"FirmwareInventory {uri}")
        name = item.get("Name") or item.get("Id") or uri
        version = item.get("Version")
        if not version:
            ctx.warn(f"韌體項目 {name} 未提供 Version")
        else:
            inventory.append({"Name": name, "Version": version})
    ctx.cache["firmware_inventory"] = inventory
    ctx.note(f"韌體項目 {len(members)} 個: "
             + "; ".join(f"{i['Name']}={i['Version']}" for i in inventory[:8]))


@testcase("UPD-003", "SoftwareInventory 可讀取", "Update", Severity.LOW, order=62)
def software_inventory(ctx: TestContext):
    svc = ctx.cache.get("update_service") or ctx.get_or_skip(
        "/redfish/v1/UpdateService", "UpdateService")
    path = (svc.get("SoftwareInventory") or {}).get("@odata.id")
    if not path:
        ctx.skip("UpdateService 未提供 SoftwareInventory 連結")
    members = ctx.collection_members(path, "SoftwareInventory 集合")
    for uri in members:
        ctx.get_or_fail(uri, f"SoftwareInventory {uri}")
    ctx.note(f"軟體項目 {len(members)} 個")
