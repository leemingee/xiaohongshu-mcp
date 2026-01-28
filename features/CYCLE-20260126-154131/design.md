# Design - Search Feeds Pagination + Filter Simplification

## 1. Overview
This change keeps existing search flow (Rod + DOM) and adds:
- Explicit max page cap (1-3) at API/MCP boundary (existing search already clamps).
- Simplified filter schema with three categories: publish_time, views, interactions.
- Post-filtering on search results for thresholds and views proxy.

No changes to non-search endpoints or login/publish flows.

## 2. Architecture & Data Flow

```
Client (HTTP/MCP)
  -> AppServer handler
      -> XiaohongshuService.SearchFeeds (Rod UI search)
          -> xiaohongshu.SearchAction.Search (UI filter + scroll)
      -> Post-filter in AppServer (views + interaction thresholds)
  -> Response
```

Key points:
- UI filter only supports sort_by + publish_time. We map interaction sort and publish_time to UI filters.
- Views and min-threshold filters are applied after search using feed interact counts.

## 3. Filter Schema (External)

```json
{
  "filters": {
    "publish_time": "一周内|半年内|一年内",
    "views": {
      "min": 1000
    },
    "interaction": {
      "sort_by": "most_liked|most_collected|most_commented",
      "min_likes": 100,
      "min_collects": 20,
      "min_comments": 10
    }
  },
  "max_pages": 2
}
```

Rules:
- `publish_time` maps to UI when value is `一周内` or `半年内`.
- `一年内` is not supported by UI; server will not apply it (documented).
- `views.min` uses `likedCount` as a proxy (documented).
- Interaction sort maps to UI sort:
  - `most_liked` -> `最多点赞`
  - `most_collected` -> `最多收藏`
  - `most_commented` -> `最多评论`

## 4. Internal Mapping

- `SearchFeedsFilter` (API/MCP) -> `xiaohongshu.FilterOption` (UI)
- `SearchPostFilter` applied after search:
  - `min_views` (mapped to likedCount)
  - `min_likes`, `min_collects`, `min_comments`

Counts are string values in feed data; parse into integers with support for Chinese units (万/亿).

## 5. Pagination

- `max_pages` applies to UI scroll loop.
- Clamp: <=0 -> 1, >3 -> 3.
- Result list is de-duplicated by feed ID.

## 6. Error Handling

- Missing keyword -> error (existing behavior).
- Invalid filter values -> error during mapping/validation.
- Post-filter parse failures -> treat as 0 to avoid hard failures (documented).

## 7. Compatibility

- Breaking change: old filter fields removed (note_type/search_scope/location/sort_by).
- MCP tool schema updated accordingly.
- HTTP API docs updated accordingly.

