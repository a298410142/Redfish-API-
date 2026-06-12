"""CHA-*：Chassis、散熱與電源驗證."""

from ..models import Severity
from ..registry import TestContext, testcase
from ..validators import VALID_CHASSIS_TYPE, check_status_object


def _chassis_uris(ctx: TestContext) -> list[str]:
    uris = ctx.cache.get("chassis_uris")
    if uris is None:
        uris = ctx.collection_members("/redfish/v1/Chassis", "Chassis 集合")
        ctx.cache["chassis_uris"] = uris
    if not uris:
        ctx.skip("Chassis 集合為空")
    return uris


def _first_chassis(ctx: TestContext) -> dict:
    uri = _chassis_uris(ctx)[0]
    return ctx.get_or_fail(uri, "Chassis")


@testcase("CHA-001", "Chassis 集合存在且非空", "Chassis", Severity.HIGH, order=40)
def chassis_collection(ctx: TestContext):
    data = ctx.get_or_fail("/redfish/v1/Chassis", "Chassis 集合")
    members = data.get("Members", [])
    ctx.expect(isinstance(members, list) and len(members) > 0,
               "Chassis 集合為空（伺服器至少應有一個機箱資源）")
    ctx.note(f"機箱數量 = {len(members)}")


@testcase("CHA-002", "Chassis 屬性與狀態", "Chassis", Severity.MEDIUM, order=41)
def chassis_props(ctx: TestContext):
    cha = _first_chassis(ctx)
    ctype = cha.get("ChassisType")
    ctx.expect(ctype is not None, "Chassis 缺少 ChassisType")
    ctx.expect(ctype in VALID_CHASSIS_TYPE, f"ChassisType 值不合法: {ctype!r}")
    for problem in check_status_object(cha.get("Status", {}), "Chassis"):
        ctx.warn(problem)
    ctx.note(f"ChassisType = {ctype}")


@testcase("CHA-003", "Thermal 溫度感測器讀值", "Chassis", Severity.MEDIUM, order=42)
def thermal_temperatures(ctx: TestContext):
    cha = _first_chassis(ctx)
    path = (cha.get("Thermal") or {}).get("@odata.id")
    if not path:
        ctx.skip("Chassis 未提供 Thermal 連結")
    thermal = ctx.get_or_skip(path, "Thermal")
    temps = thermal.get("Temperatures", [])
    if not temps:
        ctx.skip("Thermal 未提供 Temperatures")
    checked = 0
    for t in temps:
        name = t.get("Name") or t.get("MemberId") or "?"
        if (t.get("Status") or {}).get("State") == "Absent":
            continue
        reading = t.get("ReadingCelsius")
        if reading is None:
            continue
        checked += 1
        ctx.expect(isinstance(reading, (int, float)),
                   f"溫度感測器 {name} ReadingCelsius 非數值: {reading!r}")
        upper = t.get("UpperThresholdCritical")
        lower = t.get("LowerThresholdCritical")
        if isinstance(upper, (int, float)) and reading > upper:
            ctx.warn(f"溫度感測器 {name} 讀值 {reading}°C 超過上限 {upper}°C")
        if isinstance(lower, (int, float)) and reading < lower:
            ctx.warn(f"溫度感測器 {name} 讀值 {reading}°C 低於下限 {lower}°C")
    ctx.expect(checked > 0, "所有溫度感測器皆無有效讀值")
    ctx.note(f"檢查 {checked} 個溫度感測器")


@testcase("CHA-004", "Thermal 風扇讀值與健康狀態", "Chassis", Severity.MEDIUM, order=43)
def thermal_fans(ctx: TestContext):
    cha = _first_chassis(ctx)
    path = (cha.get("Thermal") or {}).get("@odata.id")
    if not path:
        ctx.skip("Chassis 未提供 Thermal 連結")
    thermal = ctx.get_or_skip(path, "Thermal")
    fans = thermal.get("Fans", [])
    if not fans:
        ctx.skip("Thermal 未提供 Fans")
    for fan in fans:
        name = fan.get("Name") or fan.get("MemberId") or "?"
        status = fan.get("Status") or {}
        if status.get("State") == "Absent":
            continue
        reading = fan.get("Reading")
        if reading is not None:
            ctx.expect(isinstance(reading, (int, float)),
                       f"風扇 {name} Reading 非數值: {reading!r}")
        health = status.get("Health")
        if health is not None and health != "OK":
            ctx.warn(f"風扇 {name} 健康狀態為 {health}")
    ctx.note(f"檢查 {len(fans)} 個風扇")


@testcase("CHA-005", "Power 電源供應器與功耗", "Chassis", Severity.MEDIUM, order=44)
def power_supplies(ctx: TestContext):
    cha = _first_chassis(ctx)
    path = (cha.get("Power") or {}).get("@odata.id")
    if not path:
        ctx.skip("Chassis 未提供 Power 連結")
    power = ctx.get_or_skip(path, "Power")
    psus = power.get("PowerSupplies", [])
    for psu in psus:
        name = psu.get("Name") or psu.get("MemberId") or "?"
        status = psu.get("Status") or {}
        if status.get("State") == "Absent":
            continue
        health = status.get("Health")
        if health is not None and health != "OK":
            ctx.warn(f"電源供應器 {name} 健康狀態為 {health}")
    watts_found = False
    for pc in power.get("PowerControl", []):
        watts = pc.get("PowerConsumedWatts")
        if watts is not None:
            ctx.expect(isinstance(watts, (int, float)) and watts >= 0,
                       f"PowerConsumedWatts 不合法: {watts!r}")
            watts_found = True
            ctx.note(f"目前功耗 = {watts} W")
    if not psus and not watts_found:
        ctx.skip("Power 未提供 PowerSupplies 或 PowerControl")
    if psus:
        ctx.note(f"電源供應器 {len(psus)} 個")


@testcase("CHA-006", "Power 電壓感測器讀值", "Chassis", Severity.LOW, order=45)
def power_voltages(ctx: TestContext):
    cha = _first_chassis(ctx)
    path = (cha.get("Power") or {}).get("@odata.id")
    if not path:
        ctx.skip("Chassis 未提供 Power 連結")
    power = ctx.get_or_skip(path, "Power")
    voltages = power.get("Voltages", [])
    if not voltages:
        ctx.skip("Power 未提供 Voltages")
    for v in voltages:
        name = v.get("Name") or v.get("MemberId") or "?"
        if (v.get("Status") or {}).get("State") == "Absent":
            continue
        reading = v.get("ReadingVolts")
        if reading is None:
            continue
        ctx.expect(isinstance(reading, (int, float)),
                   f"電壓感測器 {name} ReadingVolts 非數值: {reading!r}")
        upper = v.get("UpperThresholdCritical")
        lower = v.get("LowerThresholdCritical")
        if isinstance(upper, (int, float)) and reading > upper:
            ctx.warn(f"電壓感測器 {name} 讀值 {reading}V 超過上限 {upper}V")
        if isinstance(lower, (int, float)) and reading < lower:
            ctx.warn(f"電壓感測器 {name} 讀值 {reading}V 低於下限 {lower}V")
    ctx.note(f"檢查 {len(voltages)} 個電壓感測器")


@testcase("CHA-007", "ThermalSubsystem / PowerSubsystem（新版模型）", "Chassis", Severity.LOW, order=46)
def new_subsystems(ctx: TestContext):
    cha = _first_chassis(ctx)
    found = []
    for key, label in (("ThermalSubsystem", "ThermalSubsystem"),
                       ("PowerSubsystem", "PowerSubsystem")):
        path = (cha.get(key) or {}).get("@odata.id")
        if path:
            ctx.get_or_fail(path, label)
            found.append(label)
    if not found:
        ctx.skip("未提供 ThermalSubsystem / PowerSubsystem（2020+ 新版模型，舊韌體常見）")
    ctx.note(f"支援新版模型: {', '.join(found)}")


@testcase("CHA-008", "Sensors 集合可讀取", "Chassis", Severity.LOW, order=47)
def sensors(ctx: TestContext):
    cha = _first_chassis(ctx)
    path = (cha.get("Sensors") or {}).get("@odata.id")
    if not path:
        ctx.skip("Chassis 未提供 Sensors 連結")
    members = ctx.collection_members(path, "Sensors 集合")
    checked = 0
    for uri in members[:20]:  # 抽樣前 20 個避免大型機器過久
        sensor = ctx.get_or_fail(uri, f"Sensor {uri}")
        if "Reading" in sensor:
            checked += 1
    ctx.note(f"Sensors 共 {len(members)} 個，抽查 {checked} 個含 Reading")


@testcase("CHA-009", "Chassis Links 可解析", "Chassis", Severity.MEDIUM, order=48)
def chassis_links(ctx: TestContext):
    cha = _first_chassis(ctx)
    links = cha.get("Links", {})
    if not links:
        ctx.skip("Chassis 未提供 Links")
    resolved = 0
    for key in ("ComputerSystems", "ManagedBy"):
        for ref in links.get(key, []):
            uri = ref.get("@odata.id") if isinstance(ref, dict) else None
            if not uri:
                continue
            resp = ctx.client.get(uri)
            ctx.expect(resp.status_code == 200,
                       f"Links.{key} 連結 {uri} 回應 HTTP {resp.status_code}")
            resolved += 1
    if resolved == 0:
        ctx.skip("Links 中無 ComputerSystems / ManagedBy 連結")
    ctx.note(f"解析 {resolved} 條 Links 連結")
