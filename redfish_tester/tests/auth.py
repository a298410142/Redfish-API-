"""AUTH-*：認證與 SessionService 驗證."""

import requests

from ..client import SESSIONS_PATH
from ..models import Severity
from ..registry import TestContext, testcase

PROTECTED = "/redfish/v1/Systems"


@testcase("AUTH-001", "Basic 認證成功存取受保護資源", "Auth", Severity.CRITICAL, order=10)
def basic_auth_ok(ctx: TestContext):
    resp = ctx.client.get_unauthenticated(
        PROTECTED, auth=(ctx.config.username, ctx.config.password))
    ctx.expect(resp.status_code == 200,
               f"Basic 認證存取 {PROTECTED} 失敗: HTTP {resp.status_code}")


@testcase("AUTH-002", "錯誤密碼應回 401", "Auth", Severity.HIGH, order=11)
def wrong_password(ctx: TestContext):
    resp = ctx.client.get_unauthenticated(
        PROTECTED, auth=(ctx.config.username, ctx.config.password + "_WRONG_x9"))
    ctx.expect(resp.status_code == 401,
               f"錯誤密碼應回 401，實際 HTTP {resp.status_code}")


@testcase("AUTH-003", "無認證存取受保護資源應回 401", "Auth", Severity.HIGH, order=12)
def no_auth(ctx: TestContext):
    resp = ctx.client.get_unauthenticated(PROTECTED)
    ctx.expect(resp.status_code == 401,
               f"無認證存取應回 401，實際 HTTP {resp.status_code}")


@testcase("AUTH-004", "Session 登入回應格式", "Auth", Severity.HIGH, order=13)
def session_login(ctx: TestContext):
    resp = _post_session(ctx)
    if resp.status_code == 404:
        ctx.skip("SessionService 未實作")
    ctx.expect(resp.status_code in (200, 201),
               f"Session 登入應回 200/201，實際 HTTP {resp.status_code}")
    token = resp.headers.get("X-Auth-Token")
    location = resp.headers.get("Location")
    ctx.expect(bool(token), "回應缺少 X-Auth-Token 標頭")
    ctx.expect(bool(location), "回應缺少 Location 標頭")
    _delete_session(ctx, location, token)


@testcase("AUTH-005", "Session token 可存取受保護資源", "Auth", Severity.HIGH, order=14)
def session_token_access(ctx: TestContext):
    resp = _post_session(ctx)
    if resp.status_code == 404:
        ctx.skip("SessionService 未實作")
    ctx.expect(resp.status_code in (200, 201), f"Session 登入失敗: HTTP {resp.status_code}")
    token = resp.headers.get("X-Auth-Token")
    location = resp.headers.get("Location")
    ctx.expect(bool(token), "回應缺少 X-Auth-Token")
    try:
        check = _get_with_token(ctx, PROTECTED, token)
        ctx.expect(check.status_code == 200,
                   f"以 token 存取 {PROTECTED} 失敗: HTTP {check.status_code}")
    finally:
        _delete_session(ctx, location, token)


@testcase("AUTH-006", "Session 登出後 token 失效", "Auth", Severity.MEDIUM, order=15)
def session_logout_invalidates(ctx: TestContext):
    resp = _post_session(ctx)
    if resp.status_code == 404:
        ctx.skip("SessionService 未實作")
    ctx.expect(resp.status_code in (200, 201), f"Session 登入失敗: HTTP {resp.status_code}")
    token = resp.headers.get("X-Auth-Token")
    location = resp.headers.get("Location")
    ctx.expect(bool(token) and bool(location), "登入回應缺少 token 或 Location")

    deleted = _delete_session(ctx, location, token)
    ctx.expect(deleted is not None and deleted.status_code in (200, 202, 204),
               f"刪除 session 失敗: HTTP {deleted.status_code if deleted else '無回應'}")
    after = _get_with_token(ctx, PROTECTED, token)
    ctx.expect(after.status_code == 401,
               f"登出後 token 應失效（401），實際 HTTP {after.status_code}")


@testcase("AUTH-007", "SessionService 屬性檢查", "Auth", Severity.LOW, order=16)
def session_service_props(ctx: TestContext):
    svc = ctx.get_or_skip("/redfish/v1/SessionService", "SessionService")
    timeout = svc.get("SessionTimeout")
    if timeout is None:
        ctx.warn("SessionService 未提供 SessionTimeout")
        return
    ctx.expect(isinstance(timeout, int) and 30 <= timeout <= 86400,
               f"SessionTimeout 應介於 30~86400 秒，實際: {timeout!r}")
    ctx.note(f"SessionTimeout = {timeout}s")


# ---- 共用工具 ----

def _post_session(ctx: TestContext):
    return ctx.client.request(
        "POST", SESSIONS_PATH,
        body={"UserName": ctx.config.username, "Password": ctx.config.password},
        authenticated=False,
    )


def _get_with_token(ctx: TestContext, path: str, token: str):
    url = ctx.client._full_url(path)
    resp = requests.get(url, headers={"X-Auth-Token": token},
                        timeout=ctx.config.timeout, verify=ctx.config.verify_ssl)
    return resp


def _delete_session(ctx: TestContext, location: str | None, token: str | None):
    if not location or not token:
        return None
    url = ctx.client._full_url(location)
    try:
        return requests.delete(url, headers={"X-Auth-Token": token},
                               timeout=ctx.config.timeout,
                               verify=ctx.config.verify_ssl)
    except requests.RequestException:
        return None
