#!/usr/bin/env python3
"""重试 index.json 中状态为 INVALID 的笔记，间隔更长、重试更多次."""
import argparse
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse
import urllib.request
import http.client
from datetime import datetime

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
    req_headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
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
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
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


def main():
    parser = argparse.ArgumentParser(description="重试 INVALID 笔记")
    parser.add_argument("--research-dir", required=True, help="研究目录路径")
    parser.add_argument("--mcp-url", default=DEFAULT_MCP_URL)
    parser.add_argument("--max-retries", type=int, default=2, help="每篇最大重试次数")
    parser.add_argument("--delay", type=int, default=3, help="每次重试间隔秒数")
    args = parser.parse_args()

    research_dir = Path(args.research_dir).expanduser()
    index_path = research_dir / "index.json"
    items_dir = research_dir / "items"
    retry_log = research_dir / "run.log"

    if not index_path.exists():
        print(f"index.json not found: {index_path}")
        sys.exit(1)

    with open(index_path, encoding="utf-8") as f:
        index = json.load(f)

    # 找出所有 INVALID 的项
    invalid_items = [item for item in index.get("items", []) if item.get("status") == "INVALID"]
    print(f"Found {len(invalid_items)} INVALID items to retry")
    log_line(retry_log, f"start retry count={len(invalid_items)} max_retries={args.max_retries} delay={args.delay}s")

    if not invalid_items:
        return

    session_id = mcp_initialize(args.mcp_url)
    if not session_id:
        print("MCP initialize failed")
        sys.exit(1)

    fixed = 0
    still_invalid = 0

    for i, item in enumerate(invalid_items, 1):
        feed_id = item["feed_id"]
        xsec_token = item.get("xsec_token", "")
        source_url = item.get("source_url", "")

        log_line(retry_log, f"[{i}/{len(invalid_items)}] retrying feed_id={feed_id}")
        print(f"[{i}/{len(invalid_items)}] Retrying {feed_id}...")

        success = False
        for attempt in range(1, args.max_retries + 1):
            # 每次重试前重新初始化 session
            session_id = mcp_initialize(args.mcp_url) or session_id
            time.sleep(args.delay)

            resp = mcp_call(
                args.mcp_url, session_id, "get_feed_detail",
                {"feed_id": feed_id, "xsec_token": xsec_token, "load_all_comments": False},
                req_id=2000 + i * 10 + attempt, timeout=120,
            )
            data, err = parse_tool_text(resp)
            if err:
                log_line(retry_log, f"  attempt {attempt}/{args.max_retries} failed: {err}")
                continue

            # 成功获取 detail
            item_dir = items_dir / feed_id
            item_dir.mkdir(parents=True, exist_ok=True)

            with open(item_dir / "detail.json", "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            note = data.get("data", {}).get("note", {})
            note_title = note.get("title", "")
            note_desc = note.get("desc", "")
            with open(item_dir / "content.txt", "w", encoding="utf-8") as f:
                f.write(note_title or "")
                f.write("\n\n")
                f.write(note_desc or "")
                f.write("\n")

            # 下载图片
            image_list = note.get("imageList", [])
            images_dir = item_dir / "images"
            images_dir.mkdir(parents=True, exist_ok=True)
            images_ok = 0
            assets = []
            for img_i, img in enumerate(image_list, 1):
                url = img.get("urlDefault") or img.get("urlPre")
                if not url:
                    continue
                ext = os.path.splitext(urlparse(url).path)[1] or ".jpg"
                filename = f"image_{img_i:02d}{ext}"
                dest = images_dir / filename
                ok, dl_err, dl_attempts = download_url(url, dest, referer=source_url, attempts=3, backoff_sec=2)
                if ok:
                    images_ok += 1
                assets.append({"index": img_i, "status": "ok" if ok else "failed", "filename": filename})

            with open(item_dir / "assets.json", "w", encoding="utf-8") as f:
                json.dump({"images": assets}, f, ensure_ascii=False, indent=2)

            # 更新 index 中的状态
            item["status"] = "VALID"
            item["images"] = {"total": len(image_list), "ok": images_ok, "failed": len(image_list) - images_ok}
            item["errors"] = []
            success = True
            log_line(retry_log, f"  attempt {attempt} SUCCESS images_ok={images_ok}")
            break

        if success:
            fixed += 1
        else:
            still_invalid += 1
            log_line(retry_log, f"  all {args.max_retries} attempts failed for {feed_id}")

        # 每处理一篇就保存 index
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=2)

    log_line(retry_log, f"done fixed={fixed} still_invalid={still_invalid}")
    print(f"\nDone! Fixed: {fixed}, Still invalid: {still_invalid}")


if __name__ == "__main__":
    main()
