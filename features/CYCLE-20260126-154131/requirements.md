# Requirements - Search Feeds Pagination + Filter Simplification

## Context
用户要求在 Go 后端（MCP Server + HTTP API）增加搜索分页（最多 3 页）并精简搜索 filters，仅保留指定的三类筛选维度。不得引入与查询词无关的扩展假设（例如“湾区/非湾区”）。

## Goals (P0)
1. `search_feeds` MCP 工具支持分页参数（最多 3 页）。
2. HTTP `/api/v1/feeds/search` 支持分页参数（最多 3 页）。
3. 精简 filters，仅保留：
   - 发帖时间（最近一周 / 最近六个月 / 最近一年）
   - 浏览量（views）
   - 收藏/点赞/评论等互动指标
4. 更新文档与客户端脚本，确保调用一致且可用。

## Non-Goals (P2)
- 不引入新的搜索关键词扩展逻辑。
- 不修改搜索结果排序逻辑以外的页面抓取行为。
- 不改动非搜索相关 MCP 工具与 API。

## Functional Requirements

### Pagination
- 新增或保留 `max_pages` 参数，用于控制搜索滚动分页。
- `max_pages` 范围：1-3（超过 3 强制截断为 3）。
- 返回结果为合并去重后的 feed 列表。

### Filters (Simplified)
- **publish_time**: 可选值 `一周内`、`半年内`、`一年内`。
  - `一年内` 前端 UI 不支持，保持现有逻辑：不在 UI 上下发过滤，仅在客户端/后处理使用（文档明确）。
- **views**:
  - 由于搜索结果无“浏览量”字段，将 `views` 明确映射为 `likedCount` 的近似值（文档说明）。
- **interaction**:
  - 支持排序（`most_liked`/`most_collected`/`most_commented`）。
  - 支持阈值过滤（`min_likes`/`min_collects`/`min_comments`），基于搜索结果中的互动计数后置过滤。

### Backward Compatibility
- 过滤字段将被精简（Breaking change）：移除旧字段（note_type/search_scope/location/sort_by）。

## API Contract Changes

### MCP: `search_feeds`
- 参数 `filters` 结构更新为精简后的字段。
- 参数 `max_pages` 保持（1-3）。

### HTTP: `POST /api/v1/feeds/search`
- 请求体 `filters` 结构更新为精简字段。
- 新增/明确 `max_pages`。

## Constraints from Codebase Analysis

### Existing Patterns to Follow
- MCP handler error/JSON response pattern
- Filter conversion + validation pattern
- Scroll-based pagination + dedupe pattern
- HTTP handler request/response pattern

### Files in Scope
- `mcp_server.go`
- `mcp_handlers.go`
- `types.go`
- `handlers_api.go`
- `xiaohongshu/search.go`
- `docs/API.md`
- `README.md`
- `README_EN.md`
- `leemingee/tools/xhs_research.py`
- `leemingee/tools/search_filters.json`

### Files NOT in Scope (Danger Zones)
- `xiaohongshu/publish.go`
- `xiaohongshu/publish_video.go`
- `xiaohongshu/login.go`
- `xiaohongshu/like_favorite.go`

## Validation
- 运行 gofmt 对修改的 Go 文件格式化。
- 至少进行一次搜索请求（本地或脚本）验证 max_pages=2/3 的行为。
- 验证 filters 结构与文档一致，旧字段不再出现。
