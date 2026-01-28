# Interface Changes - Search Feeds

## MCP Tool: `search_feeds`

### Before
```json
{
  "keyword": "搜索关键词",
  "max_pages": 1,
  "filters": {
    "sort_by": "综合",
    "note_type": "不限",
    "publish_time": "不限",
    "search_scope": "不限",
    "location": "不限"
  }
}
```

### After
```json
{
  "keyword": "搜索关键词",
  "max_pages": 1,
  "filters": {
    "publish_time": "一周内",
    "views": {"min": 1000},
    "interaction": {
      "sort_by": "most_liked",
      "min_likes": 100,
      "min_collects": 20,
      "min_comments": 10
    }
  }
}
```

Notes:
- `views.min` uses `likedCount` as a proxy for views.
- `publish_time=一年内` is accepted but not applied on server-side UI filter.

## HTTP API: `POST /api/v1/feeds/search`

### Before
```json
{
  "keyword": "搜索关键词",
  "filters": {
    "sort_by": "综合",
    "note_type": "不限",
    "publish_time": "不限",
    "search_scope": "不限",
    "location": "不限"
  }
}
```

### After
```json
{
  "keyword": "搜索关键词",
  "max_pages": 2,
  "filters": {
    "publish_time": "半年内",
    "views": {"min": 2000},
    "interaction": {
      "sort_by": "most_collected",
      "min_likes": 200,
      "min_collects": 50
    }
  }
}
```

Breaking changes:
- Old filter fields are removed: `note_type`, `search_scope`, `location`, `sort_by`.
- New nested filter fields introduced.

