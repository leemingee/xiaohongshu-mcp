# Implementation Constraints

These constraints are derived from human review and MUST be followed.

## From Discovery Review (Brownfield)
- Pagination API shape: keep `max_pages` only (cap 1-3).
- Views filter maps to likes (explicit proxy).
- Interaction filter supports sort + thresholds.
- Remove old filter fields (breaking change).

## From Requirements Review
- Apply simplified filters: publish_time, views, interaction.
- Do not add extra query expansion.
- Do not touch non-search endpoints.

## From Design Review
- UI filters only for sort_by + publish_time.
- Post-filter thresholds after search.

## Existing Code Patterns
- MCP handler error + JSON formatting pattern.
- Scroll-based pagination + dedupe pattern.
- HTTP handler request/response pattern.

## Mandatory Rules
1. Clamp `max_pages` to 1-3.
2. `publish_time=一年内` is accepted but not applied in UI.
3. `views.min` uses likedCount as proxy.
4. Do not modify danger zone files.

## Verification Commands
```bash
# Format

gofmt -w handlers_api.go mcp_handlers.go mcp_server.go types.go xiaohongshu/search.go

# Tests (best effort)

go test ./...
```
