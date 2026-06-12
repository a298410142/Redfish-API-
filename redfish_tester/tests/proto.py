"""PROTO-*：Service Root 與協定層驗證."""

from ..models import Severity
from ..registry import TestContext, testcase
from ..validators import is_redfish_version, is_uuid


@testcase("PROTO-001", "Redfish 版本入口 (/redfish)", "Proto", Severity.CRITICAL, order=1)
def redfish_entry(ctx: TestContext):
    resp = ctx.client.get_unauthenticated("/redfish")
    ctx.expect(resp.status_code == 200, f"/redfish 回應 HTTP {resp.status_code}")
    data = ctx.client.parse_json(resp)
    ctx.expect(data is not None, "/redfish 回應非合法 JSON")
    v1 = data.get("v1", "")
    ctx.expect(v1.rstrip("/") == "/redfish/v1",
               f"/redfish 應回傳 {{\"v1\": \"/redfish/v1/\"}}，實際: {data}")


@testcase("PROTO-002", "Service Root 無認證可存取", "Proto", Severity.CRITICAL, order=2)
def service_root_no_auth(ctx: TestContext):
    resp = ctx.client.get_unauthenticated("/redfish/v1")
    ctx.expect(resp.status_code == 200,
               f"規範要求 /redfish/v1 無需認證即可讀取，實際 HTTP {resp.status_code}")
    ctx.expect(ctx.client.parse_json(resp) is not None, "Service Root 回應非合法 JSON")


@testcase("PROTO-003", "Service Root 必要屬性與版本格式", "Proto", Severity.HIGH, order=3)
def service_root_props(ctx: TestContext):
    root = ctx.get_or_fail("/redfish/v1", "Service Root")
    for prop in ("@odata.id", "@odata.type", "Id", "Name"):
        ctx.expect(prop in root, f"Service Root 缺少必要屬性 {prop}")
    version = root.get("RedfishVersion")
    ctx.expect(version is not None, "Service Root 缺少 RedfishVersion")
    ctx.expect(is_redfish_version(version),
               f"RedfishVersion 格式錯誤（應為 X.Y.Z）: {version!r}")
    ctx.note(f"RedfishVersion = {version}")


@testcase("PROTO-004", "Service Root UUID 格式", "Proto", Severity.LOW, order=4)
def service_root_uuid(ctx: TestContext):
    root = ctx.get_or_fail("/redfish/v1", "Service Root")
    uuid = root.get("UUID")
    if uuid is None:
        ctx.warn("Service Root 未提供 UUID（建議屬性）")
        return
    ctx.expect(is_uuid(uuid), f"UUID 非 RFC4122 格式: {uuid!r}")
    ctx.note(f"UUID = {uuid}")


@testcase("PROTO-005", "OData 服務文件 (/redfish/v1/odata)", "Proto", Severity.LOW, order=5)
def odata_doc(ctx: TestContext):
    resp = ctx.client.get("/redfish/v1/odata")
    if resp.status_code == 404:
        ctx.warn("/redfish/v1/odata 未實作（規範建議提供）")
        return
    ctx.expect(resp.status_code == 200, f"/redfish/v1/odata 回應 HTTP {resp.status_code}")
    data = ctx.client.parse_json(resp)
    ctx.expect(data is not None and "value" in data,
               "OData 服務文件缺少 value 陣列")


@testcase("PROTO-006", "OData $metadata 文件", "Proto", Severity.LOW, order=6)
def metadata_doc(ctx: TestContext):
    resp = ctx.client.get("/redfish/v1/$metadata")
    if resp.status_code == 404:
        ctx.warn("/redfish/v1/$metadata 未實作（規範建議提供）")
        return
    ctx.expect(resp.status_code == 200,
               f"/redfish/v1/$metadata 回應 HTTP {resp.status_code}")
    text = (resp.text or "").lstrip()
    ctx.expect(text.startswith("<?xml") or text.startswith("<edmx"),
               "$metadata 應為 XML 文件")


@testcase("PROTO-007", "回應 Content-Type 為 application/json", "Proto", Severity.MEDIUM, order=7)
def content_type(ctx: TestContext):
    resp = ctx.client.get("/redfish/v1")
    ctx.expect(resp.status_code == 200, f"Service Root 回應 HTTP {resp.status_code}")
    ctype = resp.headers.get("Content-Type", "")
    ctx.expect("application/json" in ctype,
               f"Content-Type 應包含 application/json，實際: {ctype!r}")


@testcase("PROTO-008", "OData-Version 標頭", "Proto", Severity.LOW, order=8)
def odata_version_header(ctx: TestContext):
    resp = ctx.client.get("/redfish/v1")
    ctx.expect(resp.status_code == 200, f"Service Root 回應 HTTP {resp.status_code}")
    value = resp.headers.get("OData-Version")
    if value is None:
        ctx.warn("回應缺少 OData-Version 標頭（規範建議 4.0）")
    elif value != "4.0":
        ctx.warn(f"OData-Version 應為 4.0，實際: {value!r}")
