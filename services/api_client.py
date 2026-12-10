"""Executes real REST requests from the API configuration screen (Python requests)."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

import requests

AUTH_TYPES = ["No Authentication", "API Key", "Bearer Token", "Basic Authentication"]


@dataclass
class ApiResult:
    ok: bool
    status_code: int | None
    elapsed_ms: int
    headers: dict
    body_text: str
    json_body: Any = None
    error: str | None = None
    request_url: str = ""


def parse_lines(text: str, sep: str) -> dict[str, str]:
    """Parse 'Key: Value' (headers) or 'key=value' (params) lines into a dict."""
    out = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or sep not in line:
            continue
        key, value = line.split(sep, 1)
        if key.strip():
            out[key.strip()] = value.strip()
    return out


def execute(config: dict, timeout: float = 10.0) -> ApiResult:
    url = (config.get("url") or "").strip()
    if not url.lower().startswith(("http://", "https://")):
        return ApiResult(False, None, 0, {}, "", error="Endpoint URL must start with http:// or https://")

    headers = parse_lines(config.get("headers", ""), ":")
    params = parse_lines(config.get("params", ""), "=")
    auth = None
    auth_type = config.get("auth_type", "No Authentication")
    if auth_type == "API Key":
        if not config.get("api_key"):
            return ApiResult(False, None, 0, {}, "", error="API Key authentication selected but no key provided.")
        headers[config.get("api_key_header") or "X-API-Key"] = config["api_key"]
    elif auth_type == "Bearer Token":
        if not config.get("bearer_token"):
            return ApiResult(False, None, 0, {}, "", error="Bearer Token authentication selected but no token provided.")
        headers["Authorization"] = f"Bearer {config['bearer_token']}"
    elif auth_type == "Basic Authentication":
        if not config.get("basic_user"):
            return ApiResult(False, None, 0, {}, "", error="Basic Authentication selected but no username provided.")
        auth = (config["basic_user"], config.get("basic_password", ""))

    json_body = None
    if config.get("method") == "POST" and (config.get("body") or "").strip():
        try:
            json_body = json.loads(config["body"])
        except json.JSONDecodeError as exc:
            return ApiResult(False, None, 0, {}, "", error=f"Request body is not valid JSON: {exc}")

    started = time.perf_counter()
    try:
        resp = requests.request(config.get("method", "GET"), url, headers=headers, params=params,
                                json=json_body, auth=auth, timeout=timeout)
    except requests.exceptions.ConnectionError:
        return ApiResult(False, None, int((time.perf_counter() - started) * 1000), {}, "",
                         error="Could not connect to the endpoint. Check the URL and that the service is reachable.")
    except requests.exceptions.Timeout:
        return ApiResult(False, None, int(timeout * 1000), {}, "", error=f"The request timed out after {timeout:.0f}s.")
    except requests.exceptions.RequestException as exc:
        return ApiResult(False, None, 0, {}, "", error=f"Request failed: {exc}")

    elapsed = int((time.perf_counter() - started) * 1000)
    try:
        parsed = resp.json()
    except ValueError:
        parsed = None
    error = None
    if not resp.ok:
        hint = {401: "Authentication failed — check the credentials.",
                403: "Access denied for these credentials.",
                404: "Endpoint not found — check the URL path."}.get(resp.status_code, resp.reason)
        error = f"HTTP {resp.status_code}: {hint}"
    return ApiResult(resp.ok, resp.status_code, elapsed, dict(resp.headers), resp.text[:20000],
                     json_body=parsed, error=error, request_url=resp.url)
