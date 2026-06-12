"""ACC-*：AccountService 驗證."""

from ..models import Severity
from ..registry import TestContext, testcase


@testcase("ACC-001", "AccountService 密碼策略合理", "Account", Severity.MEDIUM, order=70)
def account_service_props(ctx: TestContext):
    svc = ctx.get_or_skip("/redfish/v1/AccountService", "AccountService")
    min_len = svc.get("MinPasswordLength")
    if min_len is not None:
        ctx.expect(isinstance(min_len, int) and 1 <= min_len <= 64,
                   f"MinPasswordLength 不合理: {min_len!r}")
        if min_len < 8:
            ctx.warn(f"MinPasswordLength = {min_len}，建議至少 8")
    lockout = svc.get("AccountLockoutThreshold")
    if lockout is not None and not isinstance(lockout, int):
        ctx.fail(f"AccountLockoutThreshold 非整數: {lockout!r}")
    ctx.cache["account_service"] = svc
    ctx.note(f"MinPasswordLength = {min_len}")


@testcase("ACC-002", "帳號集合屬性完整", "Account", Severity.MEDIUM, order=71)
def accounts(ctx: TestContext):
    svc = ctx.cache.get("account_service") or ctx.get_or_skip(
        "/redfish/v1/AccountService", "AccountService")
    path = (svc.get("Accounts") or {}).get("@odata.id")
    if not path:
        ctx.skip("AccountService 未提供 Accounts 連結")
    members = ctx.collection_members(path, "Accounts 集合")
    ctx.expect(len(members) > 0, "Accounts 集合為空")
    account_objs = []
    for uri in members:
        acc = ctx.get_or_fail(uri, f"Account {uri}")
        account_objs.append(acc)
        for prop in ("UserName", "RoleId", "Enabled"):
            if prop not in acc:
                ctx.warn(f"帳號 {acc.get('Id', uri)} 缺少 {prop}")
    ctx.cache["accounts"] = account_objs
    enabled = sum(1 for a in account_objs if a.get("Enabled"))
    ctx.note(f"帳號 {len(members)} 個，啟用 {enabled} 個")


@testcase("ACC-003", "標準角色存在", "Account", Severity.LOW, order=72)
def roles(ctx: TestContext):
    svc = ctx.cache.get("account_service") or ctx.get_or_skip(
        "/redfish/v1/AccountService", "AccountService")
    path = (svc.get("Roles") or {}).get("@odata.id")
    if not path:
        ctx.skip("AccountService 未提供 Roles 連結")
    members = ctx.collection_members(path, "Roles 集合")
    role_ids = set()
    for uri in members:
        role = ctx.get_or_fail(uri, f"Role {uri}")
        role_ids.add(role.get("Id") or role.get("RoleId"))
    for standard in ("Administrator", "Operator", "ReadOnly"):
        if standard not in role_ids:
            ctx.warn(f"缺少標準角色 {standard}")
    ctx.note(f"角色: {', '.join(sorted(str(r) for r in role_ids))}")


@testcase("ACC-004", "帳號回應不得洩漏密碼", "Account", Severity.HIGH, order=73)
def password_not_leaked(ctx: TestContext):
    account_objs = ctx.cache.get("accounts")
    if account_objs is None:
        svc = ctx.get_or_skip("/redfish/v1/AccountService", "AccountService")
        path = (svc.get("Accounts") or {}).get("@odata.id")
        if not path:
            ctx.skip("AccountService 未提供 Accounts 連結")
        account_objs = [ctx.get_or_fail(uri) for uri in
                        ctx.collection_members(path, "Accounts 集合")]
    if not account_objs:
        ctx.skip("無帳號可檢查")
    for acc in account_objs:
        pwd = acc.get("Password", None)
        ctx.expect(pwd is None,
                   f"帳號 {acc.get('UserName', acc.get('Id', '?'))} 的 Password 屬性"
                   f"應為 null，實際洩漏值: {pwd!r}")
    ctx.note(f"檢查 {len(account_objs)} 個帳號，皆未洩漏密碼")
