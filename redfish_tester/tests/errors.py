"""ERR-*：錯誤處理行為驗證."""

from ..client import SESSIONS_PATH
from ..models import Severity
from ..registry import TestContext, testcase


@testcase("ERR-001", "不存在的 URI 回 404 與 Redfish 錯誤格式", "Errors", Severity.MEDIUM, order=95)
def not_found(ctx: TestContext):
    resp = ctx.client.get("/redfish/v1/NonExistentResource_xyz123")
    ctx.expect(resp.status_code == 404,
               f"不存在的資源應回 404，實際 HTTP {resp.status_code}")
    data = ctx.client.parse_json(resp)
    if data is None or "error" not in data:
        ctx.warn("404 回應未包含 Redfish 標準錯誤物件（error.code / @Message.ExtendedInfo）")
        return
    error = data["error"]
    if "code" not in error:
        ctx.warn("錯誤物件缺少 code")
    if "@Message.ExtendedInfo" not in error:
        ctx.warn("錯誤物件缺少 @Message.ExtendedInfo")


@testcase("ERR-002", "未認證請求回 401", "Errors", Severity.MEDIUM, order=96)
def unauthorized(ctx: TestContext):
    resp = ctx.client.get_unauthenticated("/redfish/v1/Managers")
    ctx.expect(resp.status_code == 401,
               f"未認證請求應回 401，實際 HTTP {resp.status_code}")
    if "WWW-Authenticate" not in resp.headers:
        ctx.warn("401 回應缺少 WWW-Authenticate 標頭（規範建議提供）")


@testcase("ERR-003", "Service Root 拒絕 DELETE", "Errors", Severity.LOW, order=97)
def delete_service_root(ctx: TestContext):
    resp = ctx.client.delete("/redfish/v1")
    ctx.expect(resp.status_code in (405, 403, 501),
               f"DELETE Service Root 應被拒絕（405/403/501），實際 HTTP {resp.status_code}")


@testcase("ERR-004", "格式錯誤的 JSON 回 4xx", "Errors", Severity.LOW, order=98)
def malformed_json(ctx: TestContext):
    resp = ctx.client.request("POST", SESSIONS_PATH,
                              raw_data="{this is not valid json",
                              authenticated=False)
    if resp.status_code == 404:
        ctx.skip("SessionService 未實作")
    ctx.expect(400 <= resp.status_code < 500,
               f"格式錯誤的 JSON 應回 4xx，實際 HTTP {resp.status_code}")
