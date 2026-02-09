#!/usr/bin/env python3
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
import urllib.request
import http.client

DEFAULT_MCP_URL = "http://localhost:18060/mcp"
DEFAULT_STORAGE_ROOT = os.path.expanduser("~/Downloads/xhs-research")
DEFAULT_MAX_PER_QUERY = 30


def now_ts():
    return datetime.now().isoformat(timespec="seconds")


def log_line(path, message):
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"[{now_ts()}] {message}\n")


def load_queries(path):
    queries = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            queries.append(line)
    return queries


def load_filters(path):
    if not path:
        return [{"name": "default", "params": {}}]
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    filters = data.get("filters", [])
    if not filters:
        return [{"name": "default", "params": {}}]
    return filters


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


def call_with_retry(mcp_url, session_id, tool_name, arguments, req_id, timeout, retries, backoff_sec, err_log, context):
    last_err = None
    for attempt in range(1, retries + 1):
        resp = mcp_call(mcp_url, session_id, tool_name, arguments, req_id=req_id, timeout=timeout)
        data, err = parse_tool_text(resp)
        if not err:
            return data, None, session_id
        last_err = err
        log_line(err_log, f"{context} failed attempt={attempt} error={err}")
        if tool_name == "get_feed_detail":
            session_id = mcp_initialize(mcp_url) or session_id
        time.sleep(backoff_sec * attempt)
    return None, last_err, session_id


def is_note_item(item):
    return item.get("modelType") == "note" and item.get("id")


def make_source_url(feed_id, xsec_token):
    return f"https://www.xiaohongshu.com/explore/{feed_id}?xsec_token={xsec_token}&xsec_source=pc_feed"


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


def ensure_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)


def load_index(index_path):
    if not os.path.exists(index_path):
        return None
    with open(index_path, encoding="utf-8") as f:
        return json.load(f)


def save_index(index_path, index):
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)


def determine_status(images_total, images_ok, detail_ok):
    if not detail_ok:
        return "INVALID"
    if images_total == 0:
        return "VALID"
    if images_ok > 0:
        return "VALID"
    return "PARTIAL"


def dedupe_feed_items(items):
    seen = set()
    unique = []
    duplicates = []
    for item in items:
        feed_id = item.get("id")
        if not feed_id:
            continue
        if feed_id in seen:
            duplicates.append(feed_id)
            continue
        seen.add(feed_id)
        unique.append(item)
    return unique, duplicates


def recompute_totals(items, total_queries):
    totals = {
        "queries": total_queries,
        "passes": 0,
        "unique_feeds": 0,
        "valid": 0,
        "partial": 0,
        "invalid": 0,
        "images_ok": 0,
        "images_failed": 0,
    }
    seen = set()
    for item in items:
        feed_id = item.get("feed_id")
        if feed_id:
            seen.add(feed_id)
        status = item.get("status")
        if status == "VALID":
            totals["valid"] += 1
        elif status == "PARTIAL":
            totals["partial"] += 1
        else:
            totals["invalid"] += 1
        images = item.get("images", {})
        totals["images_ok"] += images.get("ok", 0)
        totals["images_failed"] += images.get("failed", 0)
    totals["unique_feeds"] = len(seen)
    return totals


def main():
    parser = argparse.ArgumentParser(description="XHS research downloader (client-only)")
    parser.add_argument("--queries", required=True, help="Path to queries file")
    parser.add_argument("--search-name", required=True, help="Storage folder name")
    parser.add_argument("--mcp-url", default=DEFAULT_MCP_URL)
    parser.add_argument("--storage-root", default=DEFAULT_STORAGE_ROOT)
    parser.add_argument("--max-per-query", type=int, default=DEFAULT_MAX_PER_QUERY)
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--filters-file", default=None)
    parser.add_argument("--extra-queries", default=None)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    queries = load_queries(args.queries)
    if args.extra_queries:
        queries.extend(load_queries(args.extra_queries))
    if not queries:
        print("No queries found")
        sys.exit(1)

    filters = load_filters(args.filters_file)
    max_pages = args.max_pages
    if max_pages <= 0:
        max_pages = 1
    if max_pages > 3:
        max_pages = 3

    out_root = Path(args.storage_root) / args.search_name
    ensure_dir(out_root)
    items_dir = out_root / "items"
    ensure_dir(items_dir)

    run_log = out_root / "run.log"
    err_log = out_root / "errors.log"
    index_path = out_root / "index.json"

    index = load_index(index_path) if args.resume else None
    if index is None:
        index = {
            "search_name": args.search_name,
            "run_id": f"run_{int(time.time())}",
            "started_at": now_ts(),
            "finished_at": None,
            "totals": {
                "queries": 0,
                "passes": 0,
                "unique_feeds": 0,
                "valid": 0,
                "invalid": 0,
                "partial": 0,
                "images_ok": 0,
                "images_failed": 0,
            },
            "items": [],
        }

    existing_ids = set()
    for item in index.get("items", []):
        existing_ids.add(item.get("feed_id"))

    log_line(run_log, f"start queries={len(queries)} mcp_url={args.mcp_url}")

    session_id = mcp_initialize(args.mcp_url)
    if not session_id:
        log_line(err_log, "mcp initialize failed")
        print("MCP initialize failed")
        sys.exit(1)

    all_items = []
    index["totals"]["queries"] = len(queries)
    index["totals"]["passes"] = len(queries) * len(filters)

    pass_id = 0
    for qi, q in enumerate(queries, 1):
        for fobj in filters:
            pass_id += 1
            fname = fobj.get("name", "default")
            fparams = fobj.get("params", {})
            log_line(run_log, f"search start query={q} filter={fname}")
            data, err, session_id = call_with_retry(
                args.mcp_url,
                session_id,
                "search_feeds",
                {"keyword": q, "max_pages": max_pages, "filters": fparams},
                req_id=10 + pass_id,
                timeout=90,
                retries=2,
                backoff_sec=1,
                err_log=err_log,
                context=f"search query={q} filter={fname}",
            )
            if err:
                continue
            feeds = data.get("feeds", [])
            query_items = []
            for item in feeds:
                if not is_note_item(item):
                    continue
                item["_query"] = q
                item["_filter"] = {"name": fname, "params": fparams}
                query_items.append(item)
            if args.max_per_query and len(query_items) > args.max_per_query:
                query_items = query_items[: args.max_per_query]
            all_items.extend(query_items)
            log_line(run_log, f"search done query={q} filter={fname} items={len(feeds)}")

    unique_items, duplicates = dedupe_feed_items(all_items)
    index["totals"]["unique_feeds"] = len(unique_items)
    if duplicates:
        log_line(run_log, f"dedupe duplicates={len(duplicates)}")

    for idx, item in enumerate(unique_items, 1):
        feed_id = item.get("id")
        if not feed_id:
            continue
        if args.resume and feed_id in existing_ids:
            log_line(run_log, f"skip existing feed_id={feed_id}")
            continue

        xsec_token = item.get("xsecToken")
        title = item.get("noteCard", {}).get("displayTitle", "")
        query_used = item.get("_query", "")
        filter_used = item.get("_filter", None)
        source_url = make_source_url(feed_id, xsec_token)
        item_dir = items_dir / feed_id
        ensure_dir(item_dir)

        detail_ok = False
        detail_data = None
        detail_error = None

        detail_data, detail_error, session_id = call_with_retry(
            args.mcp_url,
            session_id,
            "get_feed_detail",
            {"feed_id": feed_id, "xsec_token": xsec_token, "load_all_comments": False},
            req_id=1000 + idx,
            timeout=120,
            retries=5,
            backoff_sec=10,
            err_log=err_log,
            context=f"detail feed={feed_id}",
        )
        if not detail_error:
            detail_ok = True

        images_ok = 0
        images_failed = 0
        images_total = 0
        assets = []

        if detail_ok:
            with open(item_dir / "detail.json", "w", encoding="utf-8") as f:
                json.dump(detail_data, f, ensure_ascii=False, indent=2)

            note = detail_data.get("data", {}).get("note", {})
            note_title = note.get("title") or title
            note_desc = note.get("desc", "")
            image_list = note.get("imageList", [])
            images_total = len(image_list)

            with open(item_dir / "content.txt", "w", encoding="utf-8") as f:
                f.write(note_title or "")
                f.write("\n\n")
                f.write(note_desc or "")
                f.write("\n")

            images_dir = item_dir / "images"
            ensure_dir(images_dir)

            for i, img in enumerate(image_list, 1):
                url_default = img.get("urlDefault")
                url_pre = img.get("urlPre")
                url = url_default or url_pre
                if not url:
                    assets.append({
                        "index": i,
                        "status": "failed",
                        "error": "missing_url",
                        "attempts": 0,
                    })
                    images_failed += 1
                    continue
                ext = os.path.splitext(urlparse(url).path)[1] or ".jpg"
                filename = f"image_{i:02d}{ext}"
                dest_path = images_dir / filename
                ok, err_msg, attempts = download_url(url, dest_path, referer=source_url, attempts=2)
                if not ok and url_pre and url_pre != url:
                    ok, err_msg, attempts = download_url(url_pre, dest_path, referer=source_url, attempts=2)
                if ok:
                    images_ok += 1
                    assets.append({
                        "index": i,
                        "status": "ok",
                        "url": url,
                        "filename": filename,
                        "attempts": attempts,
                    })
                else:
                    images_failed += 1
                    assets.append({
                        "index": i,
                        "status": "failed",
                        "url": url,
                        "filename": filename,
                        "attempts": attempts,
                        "error": err_msg,
                    })

            with open(item_dir / "assets.json", "w", encoding="utf-8") as f:
                json.dump({"images": assets}, f, ensure_ascii=False, indent=2)

            with open(item_dir / "source.json", "w", encoding="utf-8") as f:
                json.dump({
                    "query": query_used,
                    "filter": filter_used,
                    "source_url": source_url,
                    "feed_id": feed_id,
                    "xsec_token": xsec_token,
                }, f, ensure_ascii=False, indent=2)

        status = determine_status(images_total, images_ok, detail_ok)
        index_item = {
            "feed_id": feed_id,
            "xsec_token": xsec_token,
            "source_url": source_url,
            "title": title,
            "query": query_used,
            "filter": filter_used,
            "status": status,
            "images": {"total": images_total, "ok": images_ok, "failed": images_failed},
            "errors": [],
        }
        if not detail_ok:
            index_item["errors"].append({
                "code": "detail_fetch_failed",
                "message": detail_error or "unknown_error",
                "step": "get_feed_detail",
                "at": now_ts(),
            })
        index["items"].append(index_item)

        if status == "VALID":
            index["totals"]["valid"] += 1
        elif status == "PARTIAL":
            index["totals"]["partial"] += 1
        else:
            index["totals"]["invalid"] += 1

        index["totals"]["images_ok"] += images_ok
        index["totals"]["images_failed"] += images_failed

        save_index(index_path, index)
        log_line(run_log, f"item done feed_id={feed_id} status={status} images_ok={images_ok} images_failed={images_failed}")

    index["totals"] = recompute_totals(index.get("items", []), len(queries))
    index["finished_at"] = now_ts()
    save_index(index_path, index)
    log_line(run_log, "done")


if __name__ == "__main__":
    main()
