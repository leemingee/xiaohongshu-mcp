#!/usr/bin/env python3
"""生成 Timeline Viewer: 筛选提到学习时间线的笔记，按互动量排序"""
import argparse
import json
import re
import os
from pathlib import Path
from html import escape

# 时间线相关的正则模式
TIMELINE_PATTERNS = [
    # 学习/交易 N 年/月/周
    r'[学练做交][了易习]?\s*\d+\s*[年月周]',
    r'\d+\s*[年月周]\s*[的了]?\s*(?:交易|学习|实盘|练习|经验|历程|心得)',
    # 从...到... / 从小白到...
    r'从\s*(?:小白|新手|入门|零基础|亏损|爆仓).*(?:到|变成|成为)',
    # Day N / 第 N 天
    r'[Dd]ay\s*\d{2,}',
    r'第\s*\d+\s*[天日]',
    # 盈利/稳定盈利 时间
    r'(?:稳定|持续|开始)\s*盈利',
    r'盈利\s*(?:了)?\s*\d+\s*[年月]',
    # 经历/历程/成长
    r'(?:交易|学习|成长|蜕变)\s*(?:之路|历程|经历|过程)',
    r'\d+\s*年\s*(?:交易|学习|实盘|心得|总结|经验|感悟)',
    # 新手/入门 时间
    r'(?:新手|小白|入门)\s*到\s*(?:入门|进阶|盈利|稳定)',
    # 爆仓/亏损 → 盈利
    r'(?:爆仓|亏损|亏了)\s*.*(?:到|终于|最终|现在)',
    # 月份表述
    r'\d+\s*个月\s*(?:后|以后|之后|前|以前)',
]

COMPILED_PATTERNS = [re.compile(p) for p in TIMELINE_PATTERNS]


def match_timeline(text):
    """返回所有匹配的片段"""
    matches = []
    for pat in COMPILED_PATTERNS:
        for m in pat.finditer(text):
            matches.append(m.group())
    return list(set(matches))


def get_images(item_dir):
    images_dir = item_dir / "images"
    if not images_dir.exists():
        return []
    return sorted(
        f.name for f in images_dir.iterdir()
        if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".gif", ".webp")
    )


def main():
    parser = argparse.ArgumentParser(description="生成 Timeline Viewer HTML（筛选学习时间线笔记）")
    parser.add_argument("research_dir", help="研究结果目录路径")
    parser.add_argument("-o", "--output", help="输出 HTML 文件路径（默认在研究目录下）")
    args = parser.parse_args()

    research_dir = Path(args.research_dir).expanduser()
    items_dir = research_dir / "items"
    index_path = research_dir / "index.json"

    with open(index_path, encoding="utf-8") as f:
        index = json.load(f)

    # feed_id → item metadata (query, source_url)
    item_meta = {}
    for item in index.get("items", []):
        item_meta[item["feed_id"]] = item

    timeline_notes = []

    for feed_dir in items_dir.iterdir():
        if not feed_dir.is_dir():
            continue
        feed_id = feed_dir.name
        content_path = feed_dir / "content.txt"
        detail_path = feed_dir / "detail.json"

        if not content_path.exists():
            continue

        text = content_path.read_text(encoding="utf-8")
        matches = match_timeline(text)
        if not matches:
            continue

        # 加载 detail.json 获取互动数据
        author = ""
        likes = 0
        collects = 0
        comments = 0
        source_url = ""
        if detail_path.exists():
            try:
                detail = json.load(open(detail_path, encoding="utf-8"))
                note = detail.get("data", {}).get("note", {})
                user = note.get("user", {})
                author = user.get("nickname", "")
                interact = note.get("interactInfo", {})
                likes = int(interact.get("likedCount", "0") or "0")
                collects = int(interact.get("collectedCount", "0") or "0")
                comments = int(interact.get("commentCount", "0") or "0")
            except Exception:
                pass

        meta = item_meta.get(feed_id, {})
        source_url = meta.get("source_url", "")
        query = meta.get("query", "")

        lines = text.strip().split("\n", 1)
        title = lines[0].strip() if lines else ""
        desc = lines[1].strip() if len(lines) > 1 else ""

        images = get_images(feed_dir)

        timeline_notes.append({
            "feed_id": feed_id,
            "title": title or "无标题",
            "desc": desc,
            "author": author,
            "likes": likes,
            "collects": collects,
            "comments": comments,
            "matches": matches,
            "query": query,
            "source_url": source_url,
            "images": [f"items/{feed_id}/images/{img}" for img in images],
            "score": likes + collects * 2,  # 加权分数
        })

    # 按互动分数排序
    timeline_notes.sort(key=lambda x: x["score"], reverse=True)

    print(f"Found {len(timeline_notes)} timeline notes")

    # 生成 HTML
    feeds_json = json.dumps(timeline_notes, ensure_ascii=False)

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Timeline Notes - 学习时间线笔记</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            max-width: 1600px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
            color: #333;
        }}
        h1 {{
            color: #ff2442;
            border-bottom: 3px solid #ff2442;
            padding-bottom: 10px;
        }}
        .stats {{
            background: white;
            padding: 15px 20px;
            border-radius: 8px;
            margin-bottom: 15px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .stats span {{ margin-right: 20px; color: #666; }}
        .stats strong {{ color: #ff2442; }}

        /* 排序控制 */
        .controls {{
            background: white;
            padding: 12px 20px;
            border-radius: 8px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            display: flex;
            gap: 10px;
            align-items: center;
            flex-wrap: wrap;
        }}
        .controls label {{ color: #666; font-size: 0.9em; }}
        .sort-btn {{
            padding: 6px 14px;
            border: 1px solid #ddd;
            border-radius: 6px;
            background: white;
            cursor: pointer;
            font-size: 0.85em;
            transition: all 0.2s;
        }}
        .sort-btn:hover {{ border-color: #ff2442; color: #ff2442; }}
        .sort-btn.active {{ background: #ff2442; color: white; border-color: #ff2442; }}
        .search-input {{
            padding: 6px 12px;
            border: 1px solid #ddd;
            border-radius: 6px;
            font-size: 0.85em;
            width: 200px;
            margin-left: auto;
        }}
        .search-input:focus {{ outline: none; border-color: #ff2442; }}

        .feed-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
            gap: 16px;
        }}
        .feed-card {{
            background: white;
            border-radius: 12px;
            overflow: hidden;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            cursor: pointer;
            transition: transform 0.2s, box-shadow 0.2s;
        }}
        .feed-card:hover {{
            transform: translateY(-4px);
            box-shadow: 0 4px 16px rgba(0,0,0,0.15);
        }}
        .feed-thumb {{
            width: 100%;
            height: 200px;
            object-fit: cover;
            background: #eee;
        }}
        .feed-info {{
            padding: 12px;
        }}
        .feed-title {{
            font-size: 0.95em;
            font-weight: 600;
            color: #333;
            line-height: 1.4;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
            margin-bottom: 6px;
        }}
        .feed-author {{
            font-size: 0.8em;
            color: #999;
            margin-bottom: 6px;
        }}
        .feed-stats {{
            display: flex;
            gap: 12px;
            font-size: 0.8em;
            color: #666;
        }}
        .feed-stats .stat-likes {{ color: #ff2442; }}
        .feed-stats .stat-collects {{ color: #f0a500; }}
        .feed-stats .stat-comments {{ color: #2196F3; }}
        .feed-tags {{
            display: flex;
            flex-wrap: wrap;
            gap: 4px;
            margin-top: 6px;
        }}
        .timeline-tag {{
            background: #fff3e0;
            color: #e65100;
            padding: 2px 8px;
            border-radius: 10px;
            font-size: 0.72em;
            font-weight: 500;
        }}
        .query-tag {{
            background: #e8f5e9;
            color: #2e7d32;
            padding: 2px 8px;
            border-radius: 10px;
            font-size: 0.72em;
        }}

        /* Modal */
        .modal-overlay {{
            display: none;
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0,0,0,0.85);
            z-index: 1000;
            overflow-y: auto;
        }}
        .modal-overlay.active {{
            display: flex;
            justify-content: center;
            align-items: flex-start;
            padding: 40px 20px;
        }}
        .modal-content {{
            background: white;
            border-radius: 16px;
            max-width: 800px;
            width: 100%;
            margin: auto;
            position: relative;
        }}
        .modal-close {{
            position: absolute;
            top: -40px;
            right: 0;
            background: none;
            border: none;
            color: white;
            font-size: 32px;
            cursor: pointer;
            padding: 5px 15px;
        }}
        .modal-close:hover {{ color: #ff2442; }}
        .modal-images {{
            display: flex;
            flex-direction: column;
            align-items: center;
            background: #000;
            border-radius: 16px 16px 0 0;
        }}
        .modal-images img {{
            max-width: 100%;
            max-height: 70vh;
            object-fit: contain;
            display: none;
        }}
        .modal-images img.active {{ display: block; }}
        .image-nav {{
            display: flex;
            justify-content: center;
            align-items: center;
            gap: 20px;
            padding: 15px;
            background: #000;
        }}
        .image-nav button {{
            background: rgba(255,255,255,0.2);
            border: none;
            color: white;
            padding: 10px 20px;
            border-radius: 5px;
            cursor: pointer;
            font-size: 16px;
        }}
        .image-nav button:hover {{ background: rgba(255,255,255,0.3); }}
        .image-nav button:disabled {{ opacity: 0.3; cursor: not-allowed; }}
        .image-counter {{ color: white; font-size: 14px; }}
        .modal-body {{ padding: 25px; }}
        .modal-title {{
            font-size: 1.4em;
            font-weight: 700;
            margin-bottom: 8px;
            color: #333;
            line-height: 1.4;
        }}
        .modal-author {{
            font-size: 0.9em;
            color: #999;
            margin-bottom: 15px;
        }}
        .modal-stats {{
            display: flex;
            gap: 20px;
            margin-bottom: 15px;
            font-size: 0.9em;
        }}
        .modal-stats span {{ color: #666; }}
        .modal-stats .val {{ font-weight: 600; }}
        .modal-stats .val-likes {{ color: #ff2442; }}
        .modal-stats .val-collects {{ color: #f0a500; }}
        .modal-stats .val-comments {{ color: #2196F3; }}
        .modal-matches {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            margin-bottom: 15px;
        }}
        .modal-match-tag {{
            background: #fff3e0;
            color: #e65100;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: 500;
        }}
        .modal-desc {{
            font-size: 1em;
            line-height: 1.8;
            color: #555;
            white-space: pre-wrap;
            word-break: break-word;
        }}
        .modal-desc mark {{
            background: #fff3cd;
            padding: 1px 3px;
            border-radius: 3px;
        }}
        .modal-meta {{
            margin-top: 20px;
            padding-top: 15px;
            border-top: 1px solid #eee;
            font-size: 0.85em;
            color: #999;
            display: flex;
            justify-content: space-between;
        }}
        .modal-meta a {{ color: #ff2442; text-decoration: none; }}
        .modal-meta a:hover {{ text-decoration: underline; }}

        .modal-nav {{
            display: flex;
            justify-content: space-between;
            padding: 0 25px 20px;
        }}
        .modal-nav button {{
            padding: 8px 18px;
            background: #f5f5f5;
            border: 1px solid #ddd;
            border-radius: 8px;
            cursor: pointer;
            font-size: 0.9em;
        }}
        .modal-nav button:hover {{ background: #ff2442; color: white; border-color: #ff2442; }}
        .modal-nav button:disabled {{ opacity: 0.3; cursor: not-allowed; }}

        .keyboard-hint {{
            position: fixed;
            bottom: 20px;
            right: 20px;
            background: rgba(0,0,0,0.7);
            color: white;
            padding: 10px 15px;
            border-radius: 8px;
            font-size: 12px;
            z-index: 999;
        }}
        .keyboard-hint kbd {{
            background: rgba(255,255,255,0.2);
            padding: 2px 6px;
            border-radius: 3px;
            margin: 0 2px;
        }}
        .hidden {{ display: none !important; }}
    </style>
</head>
<body>
    <h1>Timeline Notes - 学习时间线笔记</h1>
    <div class="stats">
        <span>筛选结果: <strong id="visible-count">{len(timeline_notes)}</strong> / {len(timeline_notes)} 篇</span>
        <span>总赞: <strong>{sum(n["likes"] for n in timeline_notes):,}</strong></span>
        <span>总收藏: <strong>{sum(n["collects"] for n in timeline_notes):,}</strong></span>
    </div>
    <div class="controls">
        <label>排序:</label>
        <button class="sort-btn active" data-sort="score">综合</button>
        <button class="sort-btn" data-sort="likes">点赞</button>
        <button class="sort-btn" data-sort="collects">收藏</button>
        <button class="sort-btn" data-sort="comments">评论</button>
        <input type="text" class="search-input" id="search" placeholder="搜索标题/内容...">
    </div>
    <div class="feed-grid" id="grid"></div>

    <div class="modal-overlay" id="modal">
        <div class="modal-content">
            <button class="modal-close" onclick="closeModal()">&times;</button>
            <div class="modal-images" id="modal-images"></div>
            <div class="image-nav" id="image-nav" style="display:none;">
                <button onclick="prevImage()">&larr; 上一张</button>
                <span class="image-counter" id="image-counter"></span>
                <button onclick="nextImage()">下一张 &rarr;</button>
            </div>
            <div class="modal-body">
                <div class="modal-title" id="modal-title"></div>
                <div class="modal-author" id="modal-author"></div>
                <div class="modal-stats" id="modal-stats"></div>
                <div class="modal-matches" id="modal-matches"></div>
                <div class="modal-desc" id="modal-desc"></div>
                <div class="modal-meta" id="modal-meta"></div>
            </div>
            <div class="modal-nav">
                <button id="prev-note" onclick="prevNote()">&larr; 上一篇</button>
                <span id="note-counter" style="color:#999;font-size:0.9em;align-self:center;"></span>
                <button id="next-note" onclick="nextNote()">下一篇 &rarr;</button>
            </div>
        </div>
    </div>

    <div class="keyboard-hint">
        <kbd>&larr;</kbd> <kbd>&rarr;</kbd> 切换图片 &nbsp;|&nbsp;
        <kbd>J</kbd> <kbd>K</kbd> 上/下一篇 &nbsp;|&nbsp;
        <kbd>ESC</kbd> 关闭
    </div>

    <script>
    const allFeeds = {feeds_json};
    let displayedFeeds = [...allFeeds];
    let currentFeedIndex = -1;
    let currentImageIndex = 0;

    const grid = document.getElementById('grid');
    const searchInput = document.getElementById('search');

    function renderGrid() {{
        grid.innerHTML = '';
        displayedFeeds.forEach((feed, idx) => {{
            const thumb = feed.images.length > 0 ? feed.images[0] : '';
            const thumbHtml = thumb
                ? `<img class="feed-thumb" src="${{thumb}}" alt="" loading="lazy">`
                : '<div class="feed-thumb"></div>';
            const matchTags = feed.matches.slice(0, 3).map(m =>
                `<span class="timeline-tag">${{escHtml(m)}}</span>`
            ).join('');
            const card = document.createElement('div');
            card.className = 'feed-card';
            card.setAttribute('data-index', idx);
            card.innerHTML = `
                ${{thumbHtml}}
                <div class="feed-info">
                    <div class="feed-title">${{escHtml(feed.title)}}</div>
                    <div class="feed-author">${{escHtml(feed.author)}}</div>
                    <div class="feed-stats">
                        <span class="stat-likes">&hearts; ${{feed.likes}}</span>
                        <span class="stat-collects">&#9733; ${{feed.collects}}</span>
                        <span class="stat-comments">&#9993; ${{feed.comments}}</span>
                    </div>
                    <div class="feed-tags">
                        ${{matchTags}}
                    </div>
                </div>
            `;
            card.onclick = () => openModal(idx);
            grid.appendChild(card);
        }});
        document.getElementById('visible-count').textContent = displayedFeeds.length;
    }}

    function escHtml(s) {{
        const d = document.createElement('div');
        d.textContent = s;
        return d.innerHTML;
    }}

    function highlightMatches(text, matches) {{
        if (!matches || !matches.length) return escHtml(text);
        let result = escHtml(text);
        matches.forEach(m => {{
            const escaped = escHtml(m);
            result = result.split(escaped).join('<mark>' + escaped + '</mark>');
        }});
        return result;
    }}

    // 排序
    document.querySelectorAll('.sort-btn').forEach(btn => {{
        btn.addEventListener('click', () => {{
            document.querySelectorAll('.sort-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            const key = btn.dataset.sort;
            displayedFeeds.sort((a, b) => b[key] - a[key]);
            renderGrid();
        }});
    }});

    // 搜索
    searchInput.addEventListener('input', () => {{
        const q = searchInput.value.toLowerCase().trim();
        if (!q) {{
            displayedFeeds = [...allFeeds];
        }} else {{
            displayedFeeds = allFeeds.filter(f =>
                f.title.toLowerCase().includes(q) ||
                f.desc.toLowerCase().includes(q) ||
                f.author.toLowerCase().includes(q)
            );
        }}
        // 保持当前排序
        const activeSort = document.querySelector('.sort-btn.active');
        if (activeSort) {{
            const key = activeSort.dataset.sort;
            displayedFeeds.sort((a, b) => b[key] - a[key]);
        }}
        renderGrid();
    }});

    // Modal
    function openModal(idx) {{
        currentFeedIndex = idx;
        const feed = displayedFeeds[idx];
        if (!feed) return;
        currentImageIndex = 0;

        document.getElementById('modal-title').textContent = feed.title;
        document.getElementById('modal-author').textContent = feed.author;
        document.getElementById('modal-stats').innerHTML =
            `<span>赞 <span class="val val-likes">${{feed.likes}}</span></span>` +
            `<span>收藏 <span class="val val-collects">${{feed.collects}}</span></span>` +
            `<span>评论 <span class="val val-comments">${{feed.comments}}</span></span>`;

        document.getElementById('modal-matches').innerHTML =
            feed.matches.map(m => `<span class="modal-match-tag">${{escHtml(m)}}</span>`).join('');

        document.getElementById('modal-desc').innerHTML = highlightMatches(feed.desc, feed.matches);

        document.getElementById('modal-meta').innerHTML =
            `<span>Query: ${{escHtml(feed.query)}}</span>` +
            `<a href="${{feed.source_url}}" target="_blank">查看原文 &rarr;</a>`;

        // Images
        const imagesContainer = document.getElementById('modal-images');
        imagesContainer.innerHTML = '';
        feed.images.forEach((src, i) => {{
            const img = document.createElement('img');
            img.src = src;
            if (i === 0) img.classList.add('active');
            imagesContainer.appendChild(img);
        }});

        const nav = document.getElementById('image-nav');
        nav.style.display = feed.images.length > 1 ? 'flex' : 'none';
        updateImageCounter();

        // Note nav
        document.getElementById('note-counter').textContent = `${{idx + 1}} / ${{displayedFeeds.length}}`;
        document.getElementById('prev-note').disabled = idx === 0;
        document.getElementById('next-note').disabled = idx === displayedFeeds.length - 1;

        document.getElementById('modal').classList.add('active');
        document.body.style.overflow = 'hidden';
    }}

    function closeModal() {{
        document.getElementById('modal').classList.remove('active');
        document.body.style.overflow = '';
        currentFeedIndex = -1;
    }}

    function updateImageCounter() {{
        const feed = displayedFeeds[currentFeedIndex];
        if (!feed) return;
        document.getElementById('image-counter').textContent =
            (currentImageIndex + 1) + ' / ' + feed.images.length;
    }}

    function showImage(index) {{
        const images = document.querySelectorAll('#modal-images img');
        images.forEach((img, i) => img.classList.toggle('active', i === index));
        currentImageIndex = index;
        updateImageCounter();
    }}

    function prevImage() {{
        const feed = displayedFeeds[currentFeedIndex];
        if (!feed || feed.images.length <= 1) return;
        showImage((currentImageIndex - 1 + feed.images.length) % feed.images.length);
    }}

    function nextImage() {{
        const feed = displayedFeeds[currentFeedIndex];
        if (!feed || feed.images.length <= 1) return;
        showImage((currentImageIndex + 1) % feed.images.length);
    }}

    function prevNote() {{
        if (currentFeedIndex > 0) openModal(currentFeedIndex - 1);
    }}

    function nextNote() {{
        if (currentFeedIndex < displayedFeeds.length - 1) openModal(currentFeedIndex + 1);
    }}

    // 键盘
    document.addEventListener('keydown', function(e) {{
        if (!document.getElementById('modal').classList.contains('active')) return;
        if (e.key === 'Escape') closeModal();
        if (e.key === 'ArrowLeft') prevImage();
        if (e.key === 'ArrowRight') nextImage();
        if (e.key === 'j' || e.key === 'J') nextNote();
        if (e.key === 'k' || e.key === 'K') prevNote();
    }});

    // 点击背景关闭
    document.getElementById('modal').addEventListener('click', function(e) {{
        if (e.target === this) closeModal();
    }});

    // 初始渲染
    renderGrid();
    </script>
</body>
</html>'''

    output_path = Path(args.output) if args.output else research_dir / "viewer-timeline.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Generated: {output_path}")
    print(f"Total: {len(timeline_notes)} timeline notes")
    # 前 10 篇摘要
    for i, n in enumerate(timeline_notes[:10], 1):
        print(f"  {i}. [{n['likes']}赞 {n['collects']}藏] {n['author']} - {n['title'][:40]}")


if __name__ == "__main__":
    main()
