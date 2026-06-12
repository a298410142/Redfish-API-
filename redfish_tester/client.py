"""Redfish HTTP 客戶端：認證、重試、證據紀錄."""

from __future__ import annotations

import json
import time
from typing import Callable

import requests
import urllib3

from .models import Evidence, RESPONSE_SNIPPET_LIMIT

REDFISH_ROOT = "/redfish/v1"
SESSIONS_PATH = "/redfish/v1/SessionService/Sessions"


class RedfishClientError(Exception):
    """連線層錯誤（重試後仍失敗）."""


class RedfishClient:
    """封裝對單一 BMC 的 Redfish 存取.

    - auth: "session"（X-Auth-Token）、"basic"、"auto"（先 session 失敗則 basic）
    - 僅對連線錯誤/逾時重試，4xx/5xx 屬於測試對象不重試
    - set_recorder() 設定後，每個請求自動記錄為 Evidence
    """

    def __init__(self, config):
        self.config = config
        self.base_url = config.base_url
        self.timeout = config.timeout
        self.retries = max(0, int(config.retries))
        self._session = requests.Session()
        self._session.verify = config.verify_ssl
        if not config.verify_ssl:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        self._recorder: Callable[[Evidence], None] | None = None
        self._auth_mode = None      # 實際生效的認證模式
        self._token = None
        self._session_location = None

    # ---- 證據 ----
    def set_recorder(self, recorder: Callable[[Evidence], None] | None):
        self._recorder = recorder

    def _record(self, method, url, resp, body, elapsed_ms):
        if self._recorder is None:
            return
        snippet = ""
        status = None
        if resp is not None:
            status = resp.status_code
            text = resp.text or ""
            snippet = text[:RESPONSE_SNIPPET_LIMIT]
        req_body = None
        if body is not None:
            req_body = json.dumps(self._mask_secrets(body), ensure_ascii=False)
        self._recorder(Evidence(
            method=method, url=url, status_code=status,
            request_body=req_body, response_snippet=snippet, elapsed_ms=elapsed_ms,
        ))

    @staticmethod
    def _mask_secrets(body):
        if isinstance(body, dict):
            return {k: ("******" if k.lower() == "password" else v) for k, v in body.items()}
        return body

    # ---- 認證 ----
    def login(self):
        """依設定建立認證；session 模式失敗時 auto 會退回 basic."""
        mode = self.config.auth
        if mode in ("session", "auto"):
            try:
                self._session_login()
                self._auth_mode = "session"
                return
            except Exception:
                if mode == "session":
                    raise
        self._auth_mode = "basic"
        self._session.auth = (self.config.username, self.config.password)

    def _session_login(self):
        resp = self.request(
            "POST", SESSIONS_PATH,
            body={"UserName": self.config.username, "Password": self.config.password},
            authenticated=False,
        )
        if resp.status_code not in (200, 201):
            raise RedfishClientError(f"Session 登入失敗: HTTP {resp.status_code}")
        token = resp.headers.get("X-Auth-Token")
        if not token:
            raise RedfishClientError("Session 登入回應缺少 X-Auth-Token")
        self._token = token
        self._session_location = resp.headers.get("Location")
        self._session.headers["X-Auth-Token"] = token

    def logout(self):
        """釋放 session（避免占滿 BMC session 名額）."""
        if self._token and self._session_location:
            try:
                self.request("DELETE", self._session_location)
            except Exception:
                pass
        self._token = None
        self._session_location = None
        self._session.headers.pop("X-Auth-Token", None)
        self._session.auth = None

    @property
    def auth_mode(self):
        return self._auth_mode

    # ---- 請求 ----
    def _full_url(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return self.base_url + path

    def request(self, method: str, path: str, body=None, headers=None,
                authenticated: bool = True, raw_data: str | None = None) -> requests.Response:
        url = self._full_url(path)
        kwargs = {"timeout": self.timeout}
        if headers:
            kwargs["headers"] = headers
        if raw_data is not None:
            kwargs["data"] = raw_data
            kwargs.setdefault("headers", {}).setdefault("Content-Type", "application/json")
        elif body is not None:
            kwargs["json"] = body

        sender = self._session if authenticated else requests
        if not authenticated:
            kwargs["verify"] = self.config.verify_ssl

        last_exc = None
        for attempt in range(self.retries + 1):
            start = time.monotonic()
            try:
                resp = sender.request(method, url, **kwargs)
                elapsed = (time.monotonic() - start) * 1000
                self._record(method, url, resp, body, elapsed)
                return resp
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_exc = exc
                if attempt < self.retries:
                    time.sleep(min(2 ** attempt, 5))
        elapsed = (time.monotonic() - start) * 1000
        self._record(method, self._full_url(path), None, body, elapsed)
        raise RedfishClientError(f"連線失敗（重試 {self.retries} 次後）: {last_exc}")

    def get(self, path: str, **kw) -> requests.Response:
        return self.request("GET", path, **kw)

    def post(self, path: str, body=None, **kw) -> requests.Response:
        return self.request("POST", path, body=body, **kw)

    def patch(self, path: str, body=None, **kw) -> requests.Response:
        return self.request("PATCH", path, body=body, **kw)

    def delete(self, path: str, **kw) -> requests.Response:
        return self.request("DELETE", path, **kw)

    def get_unauthenticated(self, path: str, auth: tuple | None = None) -> requests.Response:
        """以全新的無 session 請求存取（AUTH/ERR 測試用）."""
        url = self._full_url(path)
        start = time.monotonic()
        try:
            resp = requests.get(url, timeout=self.timeout,
                                verify=self.config.verify_ssl, auth=auth)
            self._record("GET", url, resp, None, (time.monotonic() - start) * 1000)
            return resp
        except (requests.ConnectionError, requests.Timeout) as exc:
            self._record("GET", url, None, None, (time.monotonic() - start) * 1000)
            raise RedfishClientError(f"連線失敗: {exc}")

    # ---- 解析 ----
    @staticmethod
    def parse_json(resp: requests.Response):
        """容錯 JSON 解析；失敗回傳 None（不丟例外）."""
        try:
            data = resp.json()
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def get_json(self, path: str):
        """GET 並解析 JSON；非 200 或非 JSON 回傳 None."""
        try:
            resp = self.get(path)
        except RedfishClientError:
            return None
        if resp.status_code != 200:
            return None
        return self.parse_json(resp)

    def close(self):
        self.logout()
        self._session.close()
