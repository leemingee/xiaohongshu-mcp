# Discovery Review - CYCLE-20260126-154131

**Reviewer:** yoyo
**Date:** 2026-01-26
**Status:** APPROVED

## Codebase Understanding Verified
- [x] Architecture diagram accurate
- [x] Files to modify correctly identified
- [x] Danger zones correctly identified
- [x] Patterns correctly extracted

## Key Decisions Made

### KD1: Pagination API shape
- **Question:** How to expose pagination while capping to 3 pages?
- **Options:**
  - A: Keep `max_pages` only (current pattern)
  - B: Add `cursor` + return `next_cursor`
  - C: Add `page` + `page_size`
- **Decision:** A
- **Rationale:** Matches existing search behavior, minimal change, clear cap at 3 pages.

### KD2: Views filter ("浏览量")
- **Question:** No native views field in search feeds. How to handle views?
- **Options:**
  - A: Drop views filter
  - B: Map views to likes (explicit approximation)
  - C: Fetch detail per feed to infer other metrics
- **Decision:** B
- **Rationale:** Provides a usable proxy without expensive detail fetches; document clearly.

### KD3: Interaction filter semantics
- **Question:** Interaction filters by sort or thresholds?
- **Options:**
  - A: Sort-only
  - B: Thresholds-only
  - C: Both sort + thresholds
- **Decision:** C
- **Rationale:** Supports both “最xx”排序与最低互动阈值，覆盖更多使用场景。

### KD4: Breaking change tolerance for filters
- **Question:** Remove old filter fields or keep compatibility?
- **Options:**
  - A: Remove old filter fields (breaking)
  - B: Keep old fields but ignore/alias
  - C: Keep both with precedence rules
- **Decision:** A
- **Rationale:** 满足“精简 filters”要求，避免接口语义混乱。
