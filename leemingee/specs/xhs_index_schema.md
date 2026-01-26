# XHS Index Schema + Logging Spec (v0.1)

## Storage Root
- Default: `~/Downloads/xhs-research/{search_name}`

## Directory Layout
- `index.json`
- `run.log`
- `errors.log`
- `items/{feed_id}/`
  - `detail.json`
  - `content.txt`
  - `images/`
  - `assets.json`
  - `source.json`

## index.json Schema
Top level:
- `search_name` (string)
- `run_id` (string)
- `started_at` (ISO timestamp)
- `finished_at` (ISO timestamp | null)
- `totals` (object)
  - `queries` (int)
  - `passes` (int)
  - `unique_feeds` (int)
  - `valid` (int)
  - `partial` (int)
  - `invalid` (int)
  - `images_ok` (int)
  - `images_failed` (int)
- `items` (array)

Item fields:
- `feed_id` (string)
- `xsec_token` (string)
- `source_url` (string)
- `title` (string)
- `query` (string)
- `filter` (object | null)
- `status` (VALID | PARTIAL | INVALID)
- `images` (object: total/ok/failed)
- `errors` (array of error objects)

Error object:
- `code` (string)
- `message` (string)
- `step` (string)
- `at` (ISO timestamp)

## assets.json Schema
- `images`: list of {index, status, url, filename, attempts, error}

## Logging
- `run.log`: step-by-step info logs
- `errors.log`: failures only

## Failure Handling Rules
- Detail fetch failure => INVALID
- Images:
  - If images_total == 0 => VALID
  - If images_ok > 0 => VALID
  - If images_total > 0 and images_ok == 0 => PARTIAL
- Never fail entire run due to single image failure

## Retry Policy
- search_feeds: 2 retries (client-side)
- get_feed_detail: 3 retries, re-init session
- image download: 2 retries per image, fallback urlPre

## Query Limits
- `--max-per-query` limits the number of note items used per query to reduce load.

## Search Quality
- Use filter presets (sort/time) and query expansion for multi-pass collection.
