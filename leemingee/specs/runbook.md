# XHS Research Runbook (MVP)

## Prerequisites
- MCP server running at `http://localhost:18060/mcp`
- Logged-in session (cookies present)
- Python 3.11+

## Setup
1) Create query file:
   - `leemingee/tools/queries.example.txt`
2) Run the client:
   ```bash
   python3 /Users/yoyo/src/xiaohongshu-mcp/leemingee/tools/xhs_research.py \
     --queries /Users/yoyo/src/xiaohongshu-mcp/leemingee/tools/queries.example.txt \
     --search-name 2025湾区收入 \
     --mcp-url http://localhost:18060/mcp \
     --filters-file /Users/yoyo/src/xiaohongshu-mcp/leemingee/tools/search_filters.json \
     --extra-queries /Users/yoyo/src/xiaohongshu-mcp/leemingee/tools/queries.expand.txt
   ```
   Optional: limit results per query:
   ```bash
   --max-per-query 20
   ```

## Outputs
- `~/Downloads/xhs-research/{search_name}/index.json`
- `~/Downloads/xhs-research/{search_name}/run.log`
- `~/Downloads/xhs-research/{search_name}/errors.log`
- `~/Downloads/xhs-research/{search_name}/items/{feed_id}/`

## Notes
- Partial image failures do not fail the note.
- Re-run with `--resume` to skip existing feed_ids.
