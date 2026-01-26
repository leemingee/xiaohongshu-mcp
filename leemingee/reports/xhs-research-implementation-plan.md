# XHS Research Implementation Plan (Long-Term)

## Phase 0: Start Criteria (Now → Start)
**Goal**: Ensure prerequisites and environment readiness.

Tasks:
- Confirm MCP server is running and logged in
- Confirm storage root path
- Confirm query list input format

Deliverables:
- `runbook.md` with start checklist
- `queries.example.txt`

---

## Phase 1: MVP Client Pipeline (Week 1)
**Goal**: End-to-end search → dedupe → detail → download → index with reliable storage.

Tasks:
1) Task A — Client pipeline script
   - Implement search → dedupe → detail → image download
   - Support multiple passes via filter presets (sort/time)
   - Support query expansion (extra queries file)
   - Store per-feed folders and index
   - Basic retries and error handling
   - Deliverable: `leemingee/tools/xhs_research.py`

2) Task B — Storage + index schema
   - Define index.json schema and file layout
   - Provide a sample index file
   - Deliverables:
     - `leemingee/specs/xhs_index_schema.md`
     - `leemingee/specs/index.sample.json`

3) Task C — Failure handling + retry policy
   - Dedicate error codes (detail fetch, image download, parse failure)
   - Capture failures in `errors.log` and per-note `assets.json`
   - Deliverable: error policy section in `leemingee/specs/xhs_index_schema.md`

4) Task D — Logging
   - `run.log` and `errors.log` with timestamps
   - Record query + filter per item for provenance
   - Deliverable: logging section in `leemingee/specs/xhs_index_schema.md`

Definition of Done (Phase 1):
- For a small query list, all valid notes stored with metadata/text/images
- All failures are recorded without stopping the run
- Index reflects VALID/PARTIAL/INVALID correctly
 - Query expansion + filter passes produce deduped dataset

---

## Phase 2: Stable Pipeline (Week 2)
**Goal**: Improve reliability and recoverability.

Tasks:
1) Resumable runs
   - Skip completed feed_ids
   - Deliverable: resumable mode in `xhs_research.py`

2) HTML snapshot on failure
   - Save `page.html` when detail fetch fails
   - Deliverable: HTML snapshot capture

3) Improved retry strategy
   - Re-init session for detail failures
   - Backoff and limited retries per step
   - Deliverable: updated retry config

4) Search quality improvements
   - Filter presets (newest/most liked/time window)
   - Multi-pass collection with dedupe
   - Deliverable: `leemingee/tools/search_filters.json`

Definition of Done (Phase 2):
- Re-run safely on same dataset
- Failures include HTML snapshot for debugging

---

## Phase 3: MCP Tool Extensions (Optional)
**Goal**: Move client logic into MCP for reusable tooling.

Tasks:
- Add MCP tool for batch search + download
- Centralize download logic on server side

Deliverables:
- New MCP tool in Go
- Updated README/Docs

---

## Phase 4: Scale and Ops (Future)
**Goal**: Larger-scale nationwide research.

Tasks:
- Multi-query scheduling
- Pagination / scroll support
- Rate limiting policy

Deliverables:
- Scheduler and config
- Expanded index/report
