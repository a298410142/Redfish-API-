"""Mock Redfish BMC 伺服器（標準庫 http.server，開發/自測用）.

用法:
    python -m mock_server.mock_redfish_server [port]
預設帳密 admin / Passw0rd!23
"""

from __future__ import annotations

import base64
import json
import re
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .data import build_tree

DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "Passw0rd!23"

# 無需認證即可存取的路徑
_PUBLIC = {"/redfish", "/redfish/v1", "/redfish/v1/odata", "/redfish/v1/$metadata"}

_METADATA_XML = """<?xml version="1.0" encoding="UTF-8"?>
<edmx:Edmx xmlns:edmx="http://docs.oasis-open.org/odata/ns/edmx" Version="4.0">
  <edmx:DataServices/>
</edmx:Edmx>"""


def _error_body(code: str, message: str) -> dict:
    return {"error": {
        "code": code,
        "message": message,
        "@Message.ExtendedInfo": [{"MessageId": code, "Message": message}],
    }}


class MockState:
    """單一 mock BMC 實例的可變狀態."""

    def __init__(self, quirks: set[str] | None = None):
        self.tree = build_tree()
        self.credentials = {DEFAULT_USERNAME: DEFAULT_PASSWORD}
        self.tokens: dict[str, str] = {}  # token -> session uri
        self.lock = threading.Lock()
        self.next_account_id = 2
        self.next_session_id = 1
        for quirk in quirks or set():
            self._apply_quirk(quirk)

    def _apply_quirk(self, quirk: str):
        """模擬廠商缺漏：移除指定資源以驗證 SKIP 行為."""
        removals = {
            "no-virtualmedia": ["/redfish/v1/Managers/BMC/VirtualMedia"],
            "no-telemetry": ["/redfish/v1/TelemetryService"],
            "no-certificateservice": ["/redfish/v1/CertificateService"],
        }
        for uri in removals.get(quirk, []):
            self.tree.pop(uri, None)
            parts = uri.rsplit("/", 1)
            parent = self.tree.get(parts[0]) or self.tree.get("/redfish/v1")
            if parent:
                parent.pop(parts[1], None)


class MockRedfishHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    state: MockState  # 由 make_server() 注入

    # ---- 工具 ----
    def log_message(self, fmt, *args):  # 靜音
        pass

    def _send_json(self, status: int, payload: dict | None,
                   extra_headers: dict | None = None):
        body = b"" if payload is None else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("OData-Version", "4.0")
        self.send_header("Content-Length", str(len(body)))
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _send_401(self):
        self._send_json(401, _error_body("Base.1.0.NoValidSession",
                                         "Authentication required"),
                        {"WWW-Authenticate": 'Basic realm="Redfish"'})

    def _send_404(self):
        self._send_json(404, _error_body("Base.1.0.ResourceMissingAtURI",
                                         "Resource not found"))

    def _read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _authenticated(self) -> bool:
        token = self.headers.get("X-Auth-Token")
        if token:
            return token in self.state.tokens
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Basic "):
            try:
                decoded = base64.b64decode(auth[6:]).decode()
                username, _, password = decoded.partition(":")
            except Exception:
                return False
            return self.state.credentials.get(username) == password
        return False

    def _path(self) -> str:
        path = self.path.split("?", 1)[0]
        return path.rstrip("/") or "/"

    # ---- HTTP 方法 ----
    def do_GET(self):
        path = self._path()
        if path == "/redfish":
            self._send_json(200, {"v1": "/redfish/v1/"})
            return
        if path == "/redfish/v1/odata":
            self._send_json(200, {
                "@odata.context": "/redfish/v1/$metadata",
                "value": [{"name": "Service", "kind": "Singleton",
                           "url": "/redfish/v1"}],
            })
            return
        if path == "/redfish/v1/$metadata":
            body = _METADATA_XML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/xml")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path not in _PUBLIC and not self._authenticated():
            self._send_401()
            return
        with self.state.lock:
            resource = self.state.tree.get(path)
            if resource is None:
                self._send_404()
            else:
                self._send_json(200, resource)

    def do_POST(self):
        path = self._path()
        if path == "/redfish/v1/SessionService/Sessions":
            self._handle_session_create()
            return
        if not self._authenticated():
            self._send_401()
            return
        if path == "/redfish/v1/Systems/1/Actions/ComputerSystem.Reset":
            self._handle_system_reset()
            return
        if path == "/redfish/v1/Managers/BMC/Actions/Manager.Reset":
            self._handle_manager_reset()
            return
        if path == "/redfish/v1/AccountService/Accounts":
            self._handle_account_create()
            return
        self._send_404()

    def do_PATCH(self):
        path = self._path()
        if not self._authenticated():
            self._send_401()
            return
        try:
            body = json.loads(self._read_body())
        except ValueError:
            self._send_json(400, _error_body("Base.1.0.MalformedJSON",
                                             "Malformed JSON"))
            return
        with self.state.lock:
            resource = self.state.tree.get(path)
            if resource is None:
                self._send_404()
                return
            _deep_merge(resource, body)
            self._send_json(200, resource)

    def do_DELETE(self):
        path = self._path()
        if not self._authenticated():
            self._send_401()
            return
        # session 登出
        match = re.fullmatch(r"/redfish/v1/SessionService/Sessions/(\w+)", path)
        if match:
            self._handle_session_delete(path)
            return
        # 帳號刪除
        match = re.fullmatch(r"/redfish/v1/AccountService/Accounts/(\w+)", path)
        if match:
            self._handle_account_delete(path)
            return
        if path in self.state.tree:
            self._send_json(405, _error_body("Base.1.0.OperationNotAllowed",
                                             "DELETE not allowed"))
            return
        self._send_404()

    # ---- 行為實作 ----
    def _handle_session_create(self):
        try:
            body = json.loads(self._read_body())
        except ValueError:
            self._send_json(400, _error_body("Base.1.0.MalformedJSON",
                                             "Malformed JSON"))
            return
        username = body.get("UserName")
        password = body.get("Password")
        if self.state.credentials.get(username) != password:
            self._send_401()
            return
        with self.state.lock:
            session_id = str(self.state.next_session_id)
            self.state.next_session_id += 1
            token = uuid.uuid4().hex
            uri = f"/redfish/v1/SessionService/Sessions/{session_id}"
            self.state.tokens[token] = uri
            session = {
                "@odata.id": uri,
                "@odata.type": "#Session.v1_3_0.Session",
                "Id": session_id, "Name": f"Session {session_id}",
                "UserName": username,
            }
            self.state.tree[uri] = session
            col = self.state.tree["/redfish/v1/SessionService/Sessions"]
            col["Members"].append({"@odata.id": uri})
            col["Members@odata.count"] = len(col["Members"])
        self._send_json(201, session, {"X-Auth-Token": token, "Location": uri})

    def _handle_session_delete(self, uri: str):
        with self.state.lock:
            if uri not in self.state.tree:
                self._send_404()
                return
            del self.state.tree[uri]
            self.state.tokens = {t: u for t, u in self.state.tokens.items()
                                 if u != uri}
            col = self.state.tree["/redfish/v1/SessionService/Sessions"]
            col["Members"] = [m for m in col["Members"]
                              if m["@odata.id"] != uri]
            col["Members@odata.count"] = len(col["Members"])
        self._send_json(204, None)

    def _handle_system_reset(self):
        try:
            body = json.loads(self._read_body())
        except ValueError:
            self._send_json(400, _error_body("Base.1.0.MalformedJSON",
                                             "Malformed JSON"))
            return
        reset_type = body.get("ResetType")
        transitions = {
            "On": "On", "ForceOff": "Off", "GracefulShutdown": "Off",
            "GracefulRestart": "On", "ForceRestart": "On",
        }
        if reset_type not in transitions:
            self._send_json(400, _error_body(
                "Base.1.0.ActionParameterNotSupported",
                f"ResetType {reset_type} not supported"))
            return
        with self.state.lock:
            self.state.tree["/redfish/v1/Systems/1"]["PowerState"] = \
                transitions[reset_type]
        self._send_json(204, None)

    def _handle_manager_reset(self):
        try:
            body = json.loads(self._read_body())
        except ValueError:
            self._send_json(400, _error_body("Base.1.0.MalformedJSON",
                                             "Malformed JSON"))
            return
        if body.get("ResetType") not in ("GracefulRestart", "ForceRestart"):
            self._send_json(400, _error_body(
                "Base.1.0.ActionParameterNotSupported", "Unsupported ResetType"))
            return
        # 真實 BMC 會短暫離線；mock 立即恢復
        self._send_json(204, None)

    def _handle_account_create(self):
        try:
            body = json.loads(self._read_body())
        except ValueError:
            self._send_json(400, _error_body("Base.1.0.MalformedJSON",
                                             "Malformed JSON"))
            return
        username = body.get("UserName")
        password = body.get("Password")
        if not username or not password:
            self._send_json(400, _error_body("Base.1.0.PropertyMissing",
                                             "UserName and Password required"))
            return
        with self.state.lock:
            account_id = str(self.state.next_account_id)
            self.state.next_account_id += 1
            uri = f"/redfish/v1/AccountService/Accounts/{account_id}"
            account = {
                "@odata.id": uri,
                "@odata.type": "#ManagerAccount.v1_8_0.ManagerAccount",
                "Id": account_id, "Name": "User Account",
                "UserName": username,
                "RoleId": body.get("RoleId", "ReadOnly"),
                "Enabled": body.get("Enabled", True), "Password": None,
            }
            self.state.tree[uri] = account
            self.state.credentials[username] = password
            col = self.state.tree["/redfish/v1/AccountService/Accounts"]
            col["Members"].append({"@odata.id": uri})
            col["Members@odata.count"] = len(col["Members"])
        self._send_json(201, account, {"Location": uri})

    def _handle_account_delete(self, uri: str):
        with self.state.lock:
            account = self.state.tree.get(uri)
            if account is None:
                self._send_404()
                return
            if account["Id"] == "1":
                self._send_json(403, _error_body(
                    "Base.1.0.InsufficientPrivilege",
                    "Cannot delete built-in account"))
                return
            self.state.credentials.pop(account.get("UserName"), None)
            del self.state.tree[uri]
            col = self.state.tree["/redfish/v1/AccountService/Accounts"]
            col["Members"] = [m for m in col["Members"]
                              if m["@odata.id"] != uri]
            col["Members@odata.count"] = len(col["Members"])
        self._send_json(204, None)


def _deep_merge(target: dict, patch: dict):
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_merge(target[key], value)
        else:
            target[key] = value


def make_server(port: int = 0, quirks: set[str] | None = None) -> ThreadingHTTPServer:
    """建立 mock 伺服器（port=0 自動挑選埠號）."""
    state = MockState(quirks=quirks)
    handler = type("BoundHandler", (MockRedfishHandler,), {"state": state})
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = make_server(port)
    actual_port = server.server_address[1]
    print(f"Mock Redfish BMC 已啟動: http://127.0.0.1:{actual_port}/redfish/v1")
    print(f"帳號 {DEFAULT_USERNAME} / 密碼 {DEFAULT_PASSWORD}（Ctrl+C 停止）")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
