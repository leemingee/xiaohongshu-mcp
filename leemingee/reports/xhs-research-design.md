# XHS Research: Data Processing + Collection Design Doc (v0.1)

## Scope
Short-term (2 weeks) focus on:
- Data collection with strong dedupe before download
- Reliable storage + reuse (index + raw assets)
- Full content capture (metadata + text + images)
- Robust failure handling and detailed logs

Non-goals (for now):
- Pagination at scale beyond initial search page
- Video download
- Long-term analytics or report generation

## Goals and Acceptance Criteria
- Every stored record is either:
  - VALID: has metadata, text, at least one image saved (if images exist), and source URL
  - INVALID: explicitly marked with reason in index and not counted as usable
- No silent partial failures. Missing assets are recorded per-asset.
- Every note has a stable folder with raw detail JSON, text, and images.
- Full log with timestamps + per-step outcomes, plus per-note raw HTML snapshot (if available).

## Key Constraints
- XHS anti-crawl and fragile UI extraction
- Detail fetch relies on xsec_token from search/list
- Image URLs may expire
- MCP returns tool errors as text, not JSON

---

## Data Flow
1) Collect
- Inputs: list of queries
- For each query:
  - Run search_feeds
  - Extract feed_id + xsec_token + title + cover
  - Normalize into a temporary results pool

2) Dedupe (before any download)
- Dedupe key (primary): feed_id
- Fallback key: (author.userId + title + publish_time) when feed_id missing
- Keep first occurrence; record duplicates in index

3) Detail + Assets
- For each unique feed_id:
  - get_feed_detail
  - Save raw JSON
  - Extract title + desc + user + timestamps + interact info
  - Download images from note.imageList (urlDefault -> urlPre fallback)

4) Storage + Index
- Write per-feed folder
- Update index.json (append-only or rewrite)

---

## Storage Layout
Root:
- ~/Downloads/xhs-research/{search_name}/

Per search:
- index.json
- run.log
- errors.log
- raw/ (optional)
- items/{feed_id}/
  - detail.json
  - content.txt
  - images/
    - image_01.webp
    - image_02.webp
  - assets.json (per-image status)
  - source.json (query + source URLs)
  - page.html (optional, if captured)

## Index Schema (index.json)
- search_name
- run_id
- started_at
- finished_at
- totals: {queries, unique_feeds, valid, invalid, images_ok, images_failed}
- items: [
  {
    feed_id,
    xsec_token,
    source_url,
    title,
    author_id,
    author_name,
    status: VALID|INVALID|PARTIAL,
    images: {total, ok, failed},
    errors: [{code, message, step, at}]
  }
]

Status rules:
- VALID: metadata + text saved, and (images.total==0 OR images.ok>=1)
- PARTIAL: metadata + text saved, but images.ok==0 and images.total>0
- INVALID: detail fetch failed or required fields missing

---

## Failure Modes and Handling
### 1) Detail fetch returns error text (non-JSON)
- Cause: MCP tool error or page state mismatch
- Handling:
  - Detect MCP error response (result.isError or text prefix)
  - Retry with re-init session and re-navigate
  - If still fails after N retries, mark INVALID with error

### 2) noteDetailMap missing feed_id
- Cause: UI not fully loaded or wrong page state
- Handling:
  - Retry detail extraction up to N times
  - Optionally wait for URL to include feed_id and for DOM to stabilize
  - On final failure, record error and continue

### 3) Image download failure (per-image)
- Cause: URL expired, CDN transient, file write error
- Handling:
  - Retry per-image up to N times with backoff
  - If one image fails, do NOT fail note
  - Record per-image failure in assets.json and index

### 4) Search returns duplicates / rec_query
- Handling:
  - Filter modelType==note
  - Dedupe by feed_id before detail fetch

### 5) Incomplete record risk
- Handling:
  - Only mark VALID when required artifacts exist
  - Write PARTIAL if text ok but all images failed
  - Keep INVALID separate from usable dataset

---

## Retry Policy (Recommended)
- search_feeds: 2 retries, 1s then 2s backoff
- get_feed_detail:
  - 3 retries
  - Re-init session on retry
  - Re-navigate to detail URL
- image download:
  - 2 retries per image
  - Fallback to urlPre if urlDefault fails

If a note fails detail fetch after max retries:
- mark INVALID, log error, do not attempt images

If a note has images but all downloads fail:
- mark PARTIAL, keep metadata + text + raw JSON

---

## Logging Requirements
- run.log: per-query and per-note steps with timestamps
- errors.log: only failures with stack/context
- assets.json per note: per-image results (url, attempts, error)
- source.json per note: source URLs + query + timestamp
- page.html (optional): raw HTML snapshot for debugging

Example log entry:
- [2026-01-26T12:48:07-08:00] detail.fetch feed=695b898e attempt=2 error="noteDetailMap missing"
- [2026-01-26T12:48:20-08:00] image.download feed=... img=02 status=failed error="HTTP 403"

---

## Risks and Mitigations
- Anti-crawl / UI change:
  - Mitigation: retry + capture page.html on failure for future debugging
- Token expiry:
  - Mitigation: fetch detail immediately after search; store xsec_token; avoid delayed processing
- CDN rules:
  - Mitigation: retry, fallback URL, and record failures without killing task
- Data quality:
  - Mitigation: strict VALID/PARTIAL/INVALID status and only consume VALID

---

## Implementation Notes (Minimal Changes)
- Client-side script (outside MCP) can orchestrate:
  - search_feeds
  - dedupe
  - get_feed_detail
  - download images + write files
- MCP server may remain unchanged for now; robustness handled client-side
- Optional future: add MCP tool "download_feed_assets" to centralize logic

---

## Open Questions
- Target location for the storage root (default: ~/Downloads/xhs-research)
- Do we need HTML snapshot for every note or only on failure?

