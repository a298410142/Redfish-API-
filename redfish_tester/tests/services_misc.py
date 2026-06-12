"""SVC-*：Event/Task/Certificate/Telemetry 服務能力檢查."""

from ..models import Severity
from ..registry import TestContext, testcase


@testcase("SVC-001", "EventService 能力", "Services", Severity.LOW, order=80)
def event_service(ctx: TestContext):
    svc = ctx.get_or_skip("/redfish/v1/EventService", "EventService")
    info = []
    types = svc.get("EventTypesForSubscription")
    if types:
        info.append(f"EventTypes={types}")
    sse = svc.get("ServerSentEventUri")
    if sse:
        info.append(f"SSE={sse}")
    if svc.get("ServiceEnabled") is False:
        ctx.warn("EventService.ServiceEnabled 為 false")
    ctx.cache["event_service"] = svc
    ctx.note("; ".join(info) or "EventService 存在")


@testcase("SVC-002", "EventService 訂閱集合可讀取", "Services", Severity.LOW, order=81)
def event_subscriptions(ctx: TestContext):
    svc = ctx.cache.get("event_service") or ctx.get_or_skip(
        "/redfish/v1/EventService", "EventService")
    path = (svc.get("Subscriptions") or {}).get("@odata.id")
    if not path:
        ctx.skip("EventService 未提供 Subscriptions 連結")
    members = ctx.collection_members(path, "Subscriptions 集合")
    ctx.note(f"事件訂閱 {len(members)} 筆")


@testcase("SVC-003", "TaskService 與工作集合", "Services", Severity.LOW, order=82)
def task_service(ctx: TestContext):
    svc = ctx.get_or_skip("/redfish/v1/TaskService", "TaskService")
    path = (svc.get("Tasks") or {}).get("@odata.id")
    if not path:
        ctx.skip("TaskService 未提供 Tasks 連結")
    members = ctx.collection_members(path, "Tasks 集合")
    ctx.note(f"工作 {len(members)} 筆")


@testcase("SVC-004", "CertificateService 存在", "Services", Severity.LOW, order=83)
def certificate_service(ctx: TestContext):
    ctx.get_or_skip("/redfish/v1/CertificateService", "CertificateService")
    ctx.note("CertificateService 存在")


@testcase("SVC-005", "TelemetryService 存在", "Services", Severity.LOW, order=84)
def telemetry_service(ctx: TestContext):
    svc = ctx.get_or_skip("/redfish/v1/TelemetryService", "TelemetryService")
    if svc.get("ServiceEnabled") is False:
        ctx.warn("TelemetryService.ServiceEnabled 為 false")
    ctx.note("TelemetryService 存在")
