"""A tiny local REST endpoint bundled with the POC so the API screen can make real
HTTP calls without internet access or a third-party service.

Runs on http://127.0.0.1:8765 in a background thread started by the Streamlit app.
It is a demo stand-in for a broker's API, not a NuuCare production service.
"""
from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import requests

from services.sample_data import BROKER_C_API_RECORDS

HOST, PORT = "127.0.0.1", 8765
BASE_URL = f"http://{HOST}:{PORT}"
DEMO_BEARER_TOKEN = "nuucare-demo-token"
DEMO_API_KEY = "nuucare-demo-key"
DEMO_BASIC = ("demo", "demo")

ENDPOINTS = [
    ("GET", "/api/v1/health", "Health check", "None"),
    ("GET", "/api/v1/members", "Broker C member census (query: plan, limit)", "None"),
    ("GET", "/api/v1/secure/members", "Same data, requires credentials", "Bearer / API Key / Basic"),
    ("POST", "/api/v1/members/search", 'JSON body filter, e.g. {"plan": "PPO"}', "None"),
]


def _envelope(records):
    return {"broker": "Broker C (Mock API)", "count": len(records), "records": records}


def _filter(records, plan=None, limit=None):
    out = [r for r in records if not plan or r["planType"].upper() == str(plan).upper()]
    if limit:
        try:
            out = out[: max(0, int(limit))]
        except ValueError:
            pass
    return out


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the Streamlit console quiet
        pass

    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        auth = self.headers.get("Authorization", "")
        if auth == f"Bearer {DEMO_BEARER_TOKEN}" or self.headers.get("X-API-Key") == DEMO_API_KEY:
            return True
        if auth.startswith("Basic "):
            try:
                user, pwd = base64.b64decode(auth[6:]).decode().split(":", 1)
                return (user, pwd) == DEMO_BASIC
            except Exception:
                return False
        return False

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/api/v1/health":
            return self._send(200, {"status": "ok", "service": "nuucare-poc-mock-broker-api"})
        if url.path == "/api/v1/members":
            return self._send(200, _envelope(_filter(BROKER_C_API_RECORDS, q.get("plan"), q.get("limit"))))
        if url.path == "/api/v1/secure/members":
            if not self._authorized():
                return self._send(401, {"error": "unauthorized", "message": "Valid credentials required."})
            return self._send(200, _envelope(_filter(BROKER_C_API_RECORDS, q.get("plan"), q.get("limit"))))
        self._send(404, {"error": "not_found", "path": url.path})

    def do_POST(self):
        url = urlparse(self.path)
        if url.path != "/api/v1/members/search":
            return self._send(404, {"error": "not_found", "path": url.path})
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"error": "bad_request", "message": "Body must be JSON."})
        self._send(200, _envelope(_filter(BROKER_C_API_RECORDS, body.get("plan"), body.get("limit"))))


_lock = threading.Lock()
_server: ThreadingHTTPServer | None = None


def is_running() -> bool:
    try:
        return requests.get(f"{BASE_URL}/api/v1/health", timeout=1).ok
    except requests.RequestException:
        return False


def start() -> bool:
    """Start the mock server once per process. Returns True if it is reachable."""
    global _server
    with _lock:
        if _server is not None:
            return True
        try:
            _server = ThreadingHTTPServer((HOST, PORT), _Handler)
        except OSError:
            return is_running()  # port taken — fine if it is our server from another session
        threading.Thread(target=_server.serve_forever, daemon=True, name="nuucare-mock-api").start()
        return True
