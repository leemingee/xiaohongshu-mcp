# Codebase Context - Search Feeds Pagination + Filter Simplification

## 1. Architecture Overview

```
+------------------+        +-------------------------+
| HTTP API (Gin)   |        | MCP Server (go-sdk/mcp) |
| /api/v1/feeds/*  |        | /mcp tools              |
+--------+---------+        +------------+------------+
         |                               |
         +---------------+---------------+
                         v
                   AppServer
                         |
                         v
               XiaohongshuService
                         |
                         v
            xiaohongshu/* actions
     (rod browser automation + DOM)
                         |
                         v
            https://www.xiaohongshu.com
```

Data flow for search:
- HTTP: `handlers_api.go` -> `XiaohongshuService.SearchFeeds` -> `xiaohongshu.SearchAction.Search`.
- MCP: `mcp_server.go` tool -> `mcp_handlers.go:handleSearchFeeds` -> same service/action.
- Client script: `leemingee/tools/xhs_research.py` calls MCP `search_feeds`.

## 2. Files to Modify (Expected)

1) `mcp_server.go`
- Update `SearchFeedsArgs` + `FilterOption` schema to reflect new pagination + simplified filters.

2) `mcp_handlers.go`
- Adapt `handleSearchFeeds` to new pagination args and new filter struct.

3) `types.go`
- Update `SearchFeedsRequest` for HTTP API payload to match new filter schema.

4) `handlers_api.go`
- Update `searchFeedsHandler` to parse new pagination fields and filters.

5) `xiaohongshu/search.go`
- Adjust filter conversion to match new filter inputs; add post-filtering if needed.
- Pagination currently merges pages up to `maxPages` (clamped to 3).

6) `docs/API.md`
- Update search API request schema + filter docs.

7) `README.md`, `README_EN.md`
- Update `search_feeds` tool description and parameters.

8) `leemingee/tools/xhs_research.py`
- Update client arguments to pass new pagination + filter fields.

9) `leemingee/tools/search_filters.json`
- Update preset filters to match new schema.

## 3. Danger Zones (Do NOT touch)

- `xiaohongshu/publish*.go`, `xiaohongshu/login.go`, `xiaohongshu/like_favorite.go`: brittle UI automation with risk of breakage.
- `routes.go` and MCP tool registration outside search: avoid unrelated endpoint changes.
- `cookies/` and auth/session handling: not needed for search changes.

## 4. Pattern Book (Existing Patterns to Follow)

Pattern A: MCP handler error + JSON formatting
```go
if args.Keyword == "" {
    return &MCPToolResult{
        Content: []MCPContent{{Type: "text", Text: "搜索Feeds失败: 缺少关键词参数"}},
        IsError: true,
    }
}

result, err := s.xiaohongshuService.SearchFeeds(ctx, args.Keyword, maxPages, filter)
if err != nil {
    return &MCPToolResult{Content: []MCPContent{{Type: "text", Text: "搜索Feeds失败: " + err.Error()}}, IsError: true}
}

jsonData, err := json.MarshalIndent(result, "", "  ")
if err != nil {
    return &MCPToolResult{Content: []MCPContent{{Type: "text", Text: fmt.Sprintf("搜索Feeds成功，但序列化失败: %v", err)}}, IsError: true}
}
return &MCPToolResult{Content: []MCPContent{{Type: "text", Text: string(jsonData)}}}
```

Pattern B: Filter conversion + validation
```go
internalFilters, err := convertToInternalFilters(filter)
if err != nil {
    return nil, fmt.Errorf("筛选选项转换失败: %w", err)
}
for _, f := range internalFilters {
    if err := validateInternalFilterOption(f); err != nil {
        return nil, fmt.Errorf("筛选选项验证失败: %w", err)
    }
}
```

Pattern C: Pagination by scroll + dedupe
```go
if maxPages <= 0 { maxPages = 1 }
if maxPages > 3 { maxPages = 3 }

allFeeds := map[string]Feed{}
mergeFeeds(allFeeds, feeds)

for pageNum := 2; pageNum <= maxPages; pageNum++ {
    page.MustEval(`() => { window.scrollTo(0, document.body.scrollHeight); }`)
    page.MustWaitStable()
    nextResult, nerr := getFeeds()
    if nerr != nil { break }
    var nextFeeds []Feed
    if err := json.Unmarshal([]byte(nextResult), &nextFeeds); err != nil { break }
    prevCount := len(allFeeds)
    mergeFeeds(allFeeds, nextFeeds)
    if len(allFeeds) == prevCount { break }
}
```

Pattern D: HTTP API handler structure
```go
if err := c.ShouldBindJSON(&req); err != nil {
    respondError(c, http.StatusBadRequest, "INVALID_REQUEST", "请求参数错误", err.Error())
    return
}
// ... call service
respondSuccess(c, result, "搜索Feeds成功")
```

## 5. Blast Radius Analysis

- Affects MCP tool `search_feeds`, HTTP endpoint `/api/v1/feeds/search`, and research client script.
- Risk: MEDIUM. Search logic interacts with live DOM; pagination behavior changes could affect result counts.
- Validation: run targeted search test (manual or existing tests) and ensure filters still map to UI.

## 6. Key Decisions Needed

1) Pagination API shape
- [A] Keep `max_pages` only (current behavior), add optional `page` to return per-page slice.
- [B] Add `cursor` (string) and return `next_cursor` + per-page results. Cursor would be synthetic.
- [C] Add `page` + `page_size`, still capped to 3 pages, and return only that page’s delta.

2) Views filter ("浏览量")
- Current Feed schema has no views field (only like/comment/collect counts).
- [A] Drop views filter (document as unsupported).
- [B] Map views filter to likes (approximation, explicit in docs).
- [C] Fetch detail per feed to infer other metrics (expensive + slow).

3) Interaction filter semantics
- [A] Treat as sort criteria only (e.g., most_liked / most_collected / most_commented).
- [B] Support numeric thresholds (min_likes/min_collects/min_comments) via post-filtering.
- [C] Support both (sort + thresholds).

4) Breaking change tolerance for filters
- [A] Remove old filter fields from API (breaking).
- [B] Keep old fields but ignore/alias to new fields (compat).
- [C] Keep old fields and new fields side-by-side with precedence rules.

