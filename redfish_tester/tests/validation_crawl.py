"""VAL-*：全域連結爬蟲與通用結構驗證.

爬蟲只執行一次（結果存在 ctx.cache），三個測試共用結果。
"""

from collections import deque

from ..models import Severity
from ..registry import TestContext, testcase
from ..validators import VALID_HEALTH, VALID_STATE

# 不進入爬蟲的路徑（大量或非資源端點）
_EXCLUDE_PREFIXES = ("/redfish/v1/$metadata", "/redfish/v1/odata",
                     "/redfish/v1/SessionService/Sessions/",
                     "/redfish/v1/JsonSchemas", "/redfish/v1/Registries")


def _iter_odata_ids(node):
    """遞迴擷取 JSON 中所有 @odata.id 值."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "@odata.id" and isinstance(value, str):
                yield value
            else:
                yield from _iter_odata_ids(value)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_odata_ids(item)


def _crawl(ctx: TestContext) -> dict:
    """BFS 爬整棵資源樹；回傳 {uri: {"status": int, "data": dict|None}}."""
    if "crawl_results" in ctx.cache:
        return ctx.cache["crawl_results"]

    max_depth = ctx.config.crawl_depth
    max_uris = ctx.config.crawl_max_uris
    results: dict[str, dict] = {}
    queue: deque[tuple[str, int]] = deque([("/redfish/v1", 0)])
    seen = {"/redfish/v1"}
    truncated = False

    while queue:
        if max_uris and len(results) >= max_uris:
            truncated = True
            break
        uri, depth = queue.popleft()
        try:
            resp = ctx.client.get(uri)
            status = resp.status_code
            data = ctx.client.parse_json(resp) if status == 200 else None
        except Exception:
            status, data = None, None
        results[uri] = {"status": status, "data": data}

        if data is None or (max_depth and depth >= max_depth):
            continue
        for link in _iter_odata_ids(data):
            link = link.rstrip("/") or "/"
            # 去除 fragment（JSON pointer 形式的子物件參照）
            if "#" in link:
                continue
            if link in seen or not link.startswith("/redfish/v1"):
                continue
            if any(link.startswith(p) for p in _EXCLUDE_PREFIXES):
                continue
            seen.add(link)
            queue.append((link, depth + 1))

    ctx.cache["crawl_results"] = results
    ctx.cache["crawl_truncated"] = truncated
    return results


@testcase("VAL-001", "全資源樹連結爬蟲（無壞連結）", "Validation", Severity.HIGH, order=90)
def crawl_links(ctx: TestContext):
    # 爬蟲請求量大，不逐筆記錄證據以免報告爆量
    ctx.client.set_recorder(None)
    results = _crawl(ctx)
    broken = [(uri, info["status"]) for uri, info in results.items()
              if info["status"] not in (200,)]
    if broken:
        detail = "; ".join(f"{uri} → {status}" for uri, status in broken[:15])
        more = f"（僅列前 15 筆，共 {len(broken)} 筆）" if len(broken) > 15 else ""
        ctx.fail(f"發現 {len(broken)} 條壞連結{more}: {detail}")
    suffix = "（已達爬蟲上限，部分資源未檢查）" if ctx.cache.get("crawl_truncated") else ""
    ctx.note(f"爬取 {len(results)} 個資源，全部回應 200{suffix}")


@testcase("VAL-002", "所有資源含 @odata.id / @odata.type", "Validation", Severity.MEDIUM, order=91)
def odata_required_props(ctx: TestContext):
    ctx.client.set_recorder(None)
    results = _crawl(ctx)
    missing = []
    for uri, info in results.items():
        data = info["data"]
        if data is None:
            continue
        for prop in ("@odata.id", "@odata.type"):
            if prop not in data:
                missing.append(f"{uri} 缺少 {prop}")
    if missing:
        detail = "; ".join(missing[:15])
        more = f"（僅列前 15 筆，共 {len(missing)} 筆）" if len(missing) > 15 else ""
        ctx.fail(f"{len(missing)} 個資源缺少必要 @odata 屬性{more}: {detail}")
    checked = sum(1 for info in results.values() if info["data"] is not None)
    ctx.note(f"檢查 {checked} 個資源的 @odata 屬性")


@testcase("VAL-003", "所有 Status 列舉值合法", "Validation", Severity.MEDIUM, order=92)
def status_enums(ctx: TestContext):
    ctx.client.set_recorder(None)
    results = _crawl(ctx)
    problems = []

    def walk(node, uri):
        if isinstance(node, dict):
            status = node.get("Status")
            if isinstance(status, dict):
                health = status.get("Health")
                if health is not None and health not in VALID_HEALTH:
                    problems.append(f"{uri}: Health={health!r}")
                state = status.get("State")
                if state is not None and state not in VALID_STATE:
                    problems.append(f"{uri}: State={state!r}")
            for value in node.values():
                walk(value, uri)
        elif isinstance(node, list):
            for item in node:
                walk(item, uri)

    checked = 0
    for uri, info in results.items():
        if info["data"] is not None:
            checked += 1
            walk(info["data"], uri)
    if problems:
        detail = "; ".join(problems[:15])
        more = f"（僅列前 15 筆，共 {len(problems)} 筆）" if len(problems) > 15 else ""
        ctx.fail(f"{len(problems)} 個不合法 Status 值{more}: {detail}")
    ctx.note(f"檢查 {checked} 個資源的 Status 列舉值")
