#!/usr/bin/env python3
"""MCP 客户端公共函数，供 xhs_research.py 和 xhs_retry_invalid.py 共用."""
import json
import time
import http.client
import urllib.request
from datetime import datetime
from urllib.parse import urlparse

DEFAULT_MCP_URL = "http://localhost:18060/mcp"


def now_ts():
    return datetime.now().isoformat(timespec="seconds")


def log_line(path, message):
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"[{now_ts()}] {message}\n")


def http_post_json(url, payload, headers=None, timeout=30):
    parsed = urlparse(url)
    conn = http.client.HTTPConnection(parsed.hostname, parsed.port or 80, timeout=timeout)
    body = json.dumps(payload).encode("utf-8")
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if headers:
        req_headers.update(headers)
    conn.request("POST", parsed.path, body=body, headers=req_headers)
    resp = conn.getresponse()
    resp_body = resp.read()
    resp_headers = dict(resp.getheaders())
    conn.close()
    return resp.status, resp_headers, resp_body


def mcp_initialize(mcp_url):
    payload = {"jsonrpc": "2.0", "method": "initialize", "params": {}, "id": 1}
    status, headers, body = http_post_json(mcp_url, payload)
    if status != 200:
        return None
    session_id = headers.get("Mcp-Session-Id")
    if not session_id:
        for k, v in headers.items():
            if k.lower() == "mcp-session-id":
                session_id = v
                break
    return session_id


def mcp_call(mcp_url, session_id, tool_name, arguments, req_id=1, timeout=60):
    payload = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
        "id": req_id,
    }
    headers = {"Mcp-Session-Id": session_id}
    status, _, body = http_post_json(mcp_url, payload, headers=headers, timeout=timeout)
    if status != 200:
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except Exception:
        return None


def parse_tool_text(resp):
    if not resp or "result" not in resp:
        return None, "empty_response"
    result = resp.get("result", {})
    if result.get("isError"):
        text = result.get("content", [{}])[0].get("text", "")
        return None, text or "tool_error"
    content = result.get("content", [])
    if not content:
        return None, "empty_content"
    text = content[0].get("text", "")
    if not text:
        return None, "empty_text"
    try:
        return json.loads(text), None
    except Exception:
        return None, text


def download_url(url, dest_path, referer=None, attempts=2, backoff_sec=1):
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
    }
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)

    last_err = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
            with open(dest_path, "wb") as f:
                f.write(data)
            return True, None, attempt
        except Exception as e:
            last_err = str(e)
            time.sleep(backoff_sec * attempt)
    return False, last_err, attempts
