"""WR-*：寫入類測試（需 --enable-write 明確啟用）.

原則：記錄原狀 → 動作 → 驗證 → finally 還原。
BMC reset 永遠排在最後（order 最大）。
"""

import random
import string
import time

import requests

from ..models import Severity
from ..registry import TestContext, testcase

POLL_INTERVAL_S = 10
POWER_TIMEOUT_S = 600
BMC_REBOOT_TIMEOUT_S = 600


def _first_system_uri(ctx: TestContext) -> str:
    uris = ctx.cache.get("system_uris") or ctx.collection_members(
        "/redfish/v1/Systems", "Systems 集合")
    if not uris:
        ctx.skip("Systems 集合為空")
    return uris[0]


def _first_manager_uri(ctx: TestContext) -> str:
    uris = ctx.cache.get("manager_uris") or ctx.collection_members(
        "/redfish/v1/Managers", "Managers 集合")
    if not uris:
        ctx.skip("Managers 集合為空")
    return uris[0]


def _wait_power_state(ctx: TestContext, sys_uri: str, expected: set[str],
                      timeout_s: float) -> str:
    """輪詢 PowerState 直到進入 expected 之一或逾時；回傳最後狀態."""
    deadline = time.monotonic() + timeout_s
    state = "?"
    while time.monotonic() < deadline:
        data = ctx.client.get_json(sys_uri)
        if data:
            state = data.get("PowerState", "?")
            if state in expected:
                return state
        time.sleep(POLL_INTERVAL_S)
    return state


def _reset_system(ctx: TestContext, sys_uri: str, reset_type: str):
    sys0 = ctx.get_or_fail(sys_uri, "ComputerSystem")
    reset = (sys0.get("Actions") or {}).get("#ComputerSystem.Reset")
    if not isinstance(reset, dict) or "target" not in reset:
        ctx.skip("ComputerSystem 未提供 Reset action")
    allowed = reset.get("ResetType@Redfish.AllowableValues")
    if allowed and reset_type not in allowed:
        ctx.skip(f"BMC 不支援 ResetType={reset_type}（可用: {allowed}）")
    resp = ctx.client.post(reset["target"], body={"ResetType": reset_type})
    ctx.expect(resp.status_code in (200, 202, 204),
               f"Reset({reset_type}) 失敗: HTTP {resp.status_code}")


@testcase("WR-PWR-001", "電源重啟 (GracefulRestart) 並恢復", "Write",
          Severity.HIGH, writes=True, write_group="power", order=200)
def graceful_restart(ctx: TestContext):
    sys_uri = _first_system_uri(ctx)
    sys0 = ctx.get_or_fail(sys_uri, "ComputerSystem")
    state = sys0.get("PowerState")
    if state != "On":
        ctx.skip(f"系統電源狀態為 {state}，僅在 On 時執行重啟測試")
    ctx.note(f"原始 PowerState = {state}")
    _reset_system(ctx, sys_uri, "GracefulRestart")
    final = _wait_power_state(ctx, sys_uri, {"On"}, POWER_TIMEOUT_S)
    ctx.expect(final == "On",
               f"重啟後 {POWER_TIMEOUT_S}s 內未回到 On，最後狀態: {final}")
    ctx.note("重啟後系統已回到 On")


@testcase("WR-PWR-002", "電源關閉/開啟循環 (ForceOff → On)", "Write",
          Severity.HIGH, writes=True, write_group="power-cycle", order=210)
def power_cycle(ctx: TestContext):
    sys_uri = _first_system_uri(ctx)
    sys0 = ctx.get_or_fail(sys_uri, "ComputerSystem")
    original = sys0.get("PowerState")
    if original != "On":
        ctx.skip(f"系統電源狀態為 {original}，僅在 On 時執行斷電循環測試")
    try:
        _reset_system(ctx, sys_uri, "ForceOff")
        state = _wait_power_state(ctx, sys_uri, {"Off"}, POWER_TIMEOUT_S)
        ctx.expect(state == "Off", f"ForceOff 後未進入 Off，最後狀態: {state}")
        ctx.note("已確認 Off")
    finally:
        # 無論如何嘗試把電源開回來
        _reset_system(ctx, sys_uri, "On")
        state = _wait_power_state(ctx, sys_uri, {"On"}, POWER_TIMEOUT_S)
        ctx.expect(state == "On", f"重新開機後未回到 On，最後狀態: {state}")
        ctx.note("已恢復 On")


@testcase("WR-BOOT-001", "Boot override 設定與還原", "Write",
          Severity.MEDIUM, writes=True, write_group="boot", order=220)
def boot_override_cycle(ctx: TestContext):
    sys_uri = _first_system_uri(ctx)
    sys0 = ctx.get_or_fail(sys_uri, "ComputerSystem")
    boot = sys0.get("Boot")
    if not isinstance(boot, dict) or "BootSourceOverrideTarget" not in boot:
        ctx.skip("ComputerSystem 未支援 Boot override")
    allowed = boot.get("BootSourceOverrideTarget@Redfish.AllowableValues") or []
    test_target = "Pxe" if "Pxe" in allowed else None
    if test_target is None:
        candidates = [v for v in allowed if v != boot.get("BootSourceOverrideTarget")]
        test_target = candidates[0] if candidates else None
    if test_target is None:
        ctx.skip(f"無可用的測試 Boot override 值（AllowableValues: {allowed}）")

    original = {
        "BootSourceOverrideTarget": boot.get("BootSourceOverrideTarget"),
        "BootSourceOverrideEnabled": boot.get("BootSourceOverrideEnabled"),
    }
    ctx.note(f"原始設定: {original}")
    try:
        resp = ctx.client.patch(sys_uri, body={"Boot": {
            "BootSourceOverrideTarget": test_target,
            "BootSourceOverrideEnabled": "Once",
        }})
        ctx.expect(resp.status_code in (200, 202, 204),
                   f"PATCH Boot override 失敗: HTTP {resp.status_code}")
        after = ctx.get_or_fail(sys_uri)["Boot"]
        ctx.expect(after.get("BootSourceOverrideTarget") == test_target,
                   f"設定後讀回值不符: {after.get('BootSourceOverrideTarget')!r}"
                   f" != {test_target!r}")
        ctx.note(f"已驗證設定 {test_target} 生效")
    finally:
        restore = {k: v for k, v in original.items() if v is not None}
        if restore:
            resp = ctx.client.patch(sys_uri, body={"Boot": restore})
            restored = ctx.get_or_fail(sys_uri)["Boot"]
            ctx.expect(
                restored.get("BootSourceOverrideTarget")
                == original["BootSourceOverrideTarget"],
                f"還原失敗：讀回 {restored.get('BootSourceOverrideTarget')!r}，"
                f"預期 {original['BootSourceOverrideTarget']!r}")
            ctx.note("已還原原始設定")


@testcase("WR-ACC-001", "測試帳號建立/登入/刪除", "Write",
          Severity.MEDIUM, writes=True, write_group="account", order=230)
def account_lifecycle(ctx: TestContext):
    svc = ctx.get_or_skip("/redfish/v1/AccountService", "AccountService")
    accounts_path = (svc.get("Accounts") or {}).get("@odata.id")
    if not accounts_path:
        ctx.skip("AccountService 未提供 Accounts 連結")

    username = "rftest_" + "".join(random.choices(string.ascii_lowercase, k=6))
    password = "Rf!" + "".join(
        random.choices(string.ascii_letters + string.digits, k=10)) + "9a"
    account_uri = None
    try:
        resp = ctx.client.post(accounts_path, body={
            "UserName": username, "Password": password,
            "RoleId": "ReadOnly", "Enabled": True,
        })
        if resp.status_code in (405, 501):
            ctx.skip(f"BMC 不允許透過 Redfish 建立帳號（HTTP {resp.status_code}）")
        ctx.expect(resp.status_code in (200, 201, 204),
                   f"建立帳號失敗: HTTP {resp.status_code}")
        account_uri = resp.headers.get("Location")
        if not account_uri:
            # 部分 BMC 不回 Location：搜尋集合找回
            for uri in ctx.collection_members(accounts_path):
                acc = ctx.client.get_json(uri) or {}
                if acc.get("UserName") == username:
                    account_uri = uri
                    break
        ctx.expect(bool(account_uri), "無法取得新帳號的 URI")
        ctx.note(f"已建立測試帳號 {username}")

        check = ctx.client.get_unauthenticated(
            "/redfish/v1/Systems", auth=(username, password))
        ctx.expect(check.status_code == 200,
                   f"以新帳號登入失敗: HTTP {check.status_code}")
        ctx.note("新帳號登入驗證成功")
    finally:
        if account_uri:
            resp = ctx.client.delete(account_uri)
            ctx.expect(resp.status_code in (200, 202, 204),
                       f"刪除測試帳號失敗（請手動移除 {username}）: "
                       f"HTTP {resp.status_code}")
            after = ctx.client.get_unauthenticated(
                "/redfish/v1/Systems", auth=(username, password))
            ctx.expect(after.status_code == 401,
                       f"刪除後帳號仍可登入: HTTP {after.status_code}")
            ctx.note("測試帳號已刪除並確認失效")


@testcase("WR-NET-001", "BMC HostName 修改與還原", "Write",
          Severity.MEDIUM, writes=True, write_group="network", order=240)
def hostname_cycle(ctx: TestContext):
    mgr_uri = _first_manager_uri(ctx)
    mgr = ctx.get_or_fail(mgr_uri, "Manager")
    np_path = (mgr.get("NetworkProtocol") or {}).get("@odata.id")
    if not np_path:
        ctx.skip("Manager 未提供 NetworkProtocol 連結")
    np = ctx.get_or_skip(np_path, "NetworkProtocol")
    original = np.get("HostName")
    if original is None:
        ctx.skip("NetworkProtocol 未提供 HostName")
    test_name = "rftest-host"
    ctx.note(f"原始 HostName = {original!r}")
    try:
        resp = ctx.client.patch(np_path, body={"HostName": test_name})
        if resp.status_code in (405, 501):
            ctx.skip(f"BMC 不允許修改 HostName（HTTP {resp.status_code}）")
        ctx.expect(resp.status_code in (200, 202, 204),
                   f"PATCH HostName 失敗: HTTP {resp.status_code}")
        after = ctx.get_or_fail(np_path)
        ctx.expect(after.get("HostName") == test_name,
                   f"設定後讀回值不符: {after.get('HostName')!r}")
        ctx.note(f"已驗證 HostName 修改為 {test_name}")
    finally:
        resp = ctx.client.patch(np_path, body={"HostName": original})
        restored = ctx.get_or_fail(np_path)
        ctx.expect(restored.get("HostName") == original,
                   f"還原 HostName 失敗：讀回 {restored.get('HostName')!r}，"
                   f"預期 {original!r}")
        ctx.note("HostName 已還原")


@testcase("WR-BMC-001", "BMC 重啟並等待恢復（永遠最後執行）", "Write",
          Severity.HIGH, writes=True, write_group="bmc-reset", order=999)
def bmc_reset(ctx: TestContext):
    mgr_uri = _first_manager_uri(ctx)
    mgr = ctx.get_or_fail(mgr_uri, "Manager")
    reset = (mgr.get("Actions") or {}).get("#Manager.Reset")
    if not isinstance(reset, dict) or "target" not in reset:
        ctx.skip("Manager 未提供 Reset action")
    allowed = reset.get("ResetType@Redfish.AllowableValues")
    reset_type = "GracefulRestart"
    if allowed and reset_type not in allowed:
        reset_type = "ForceRestart" if "ForceRestart" in allowed else None
        if reset_type is None:
            ctx.skip(f"無可用的 Manager ResetType（可用: {allowed}）")

    resp = ctx.client.post(reset["target"], body={"ResetType": reset_type})
    ctx.expect(resp.status_code in (200, 202, 204),
               f"Manager.Reset({reset_type}) 失敗: HTTP {resp.status_code}")
    ctx.note(f"已送出 BMC 重啟（{reset_type}），開始輪詢恢復狀態")

    time.sleep(POLL_INTERVAL_S)
    deadline = time.monotonic() + BMC_REBOOT_TIMEOUT_S
    while time.monotonic() < deadline:
        try:
            check = ctx.client.get_unauthenticated("/redfish/v1")
            if check.status_code == 200:
                ctx.note("BMC 已恢復服務")
                return
        except requests.RequestException:
            pass
        except Exception:
            pass
        time.sleep(POLL_INTERVAL_S)
    ctx.fail(f"BMC 重啟後 {BMC_REBOOT_TIMEOUT_S}s 內未恢復服務")
