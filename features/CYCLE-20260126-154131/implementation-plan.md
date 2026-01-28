# Implementation Plan - Search Feeds Filters & Pagination

1. Define new filter structs in main package
   - `SearchFeedsFilter`, `ViewsFilter`, `InteractionFilter`.
   - Add validation helper for allowed values.

2. Update MCP tool schema
   - Modify `SearchFeedsArgs` to use new filter struct.
   - Update jsonschema tags.

3. Update HTTP request types
   - Modify `SearchFeedsRequest` in `types.go` to use new filter struct.

4. Map external filters -> UI filters + post-filters
   - Add helper to map `interaction.sort_by` to UI `SortBy` values.
   - Build `SearchPostFilter` for min_* thresholds and views proxy.

5. Apply post-filtering
   - Add helper to parse count strings (support 万/亿).
   - Filter feeds after `SearchFeeds` returns in handlers.

6. Update docs + client
   - `docs/API.md`, `README.md`, `README_EN.md`.
   - Update `leemingee/tools/xhs_research.py` and `search_filters.json`.

7. Format + verify
   - gofmt modified Go files.
   - Run `go test ./...` (best effort).

