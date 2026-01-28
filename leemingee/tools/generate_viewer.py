#!/usr/bin/env python3
"""生成 HTML 浏览器，用于查看 xhs_research.py 下载的内容

点击卡片直接在 Modal 中查看完整内容，无需跳转。
"""
import argparse
import json
import os
from pathlib import Path
from html import escape


def load_index(research_dir):
    index_path = Path(research_dir) / "index.json"
    if not index_path.exists():
        return None
    with open(index_path, encoding="utf-8") as f:
        return json.load(f)


def load_content(item_dir):
    content_path = item_dir / "content.txt"
    if not content_path.exists():
        return "", ""
    with open(content_path, encoding="utf-8") as f:
        text = f.read()
    lines = text.strip().split("\n", 1)
    title = lines[0].strip() if lines else ""
    desc = lines[1].strip() if len(lines) > 1 else ""
    return title, desc


def get_images(item_dir):
    images_dir = item_dir / "images"
    if not images_dir.exists():
        return []
    images = []
    for f in sorted(images_dir.iterdir()):
        if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
            images.append(f.name)
    return images


def generate_html(research_dir, output_path=None):
    research_dir = Path(research_dir)
    index = load_index(research_dir)
    if not index:
        print(f"No index.json found in {research_dir}")
        return None

    search_name = index.get("search_name", "XHS Research")
    totals = index.get("totals", {})
    items = index.get("items", [])
    items_dir = research_dir / "items"

    # 按 query 分组
    by_query = {}
    for item in items:
        query = item.get("query", "unknown")
        if query not in by_query:
            by_query[query] = []
        by_query[query].append(item)

    # 生成所有 feed 数据供 JS 使用
    feeds_data = []
    for item in items:
        feed_id = item.get("feed_id", "")
        item_path = items_dir / feed_id
        title, desc = load_content(item_path)
        images = get_images(item_path)
        feeds_data.append({
            "feed_id": feed_id,
            "title": title or item.get("title", "无标题"),
            "desc": desc,
            "images": [f"items/{feed_id}/images/{img}" for img in images],
            "source_url": item.get("source_url", ""),
            "query": item.get("query", ""),
            "status": item.get("status", "UNKNOWN"),
        })

    feeds_json = json.dumps(feeds_data, ensure_ascii=False)

    html_parts = [f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{escape(search_name)} - XHS Research Viewer</title>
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
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .stats span {{
            margin-right: 20px;
            color: #666;
        }}
        .stats strong {{ color: #ff2442; }}
        .query-section {{
            margin-bottom: 30px;
        }}
        .query-title {{
            font-size: 1.3em;
            color: #333;
            margin: 20px 0 15px;
            padding: 12px 15px;
            background: linear-gradient(135deg, #ff2442 0%, #ff6b6b 100%);
            color: white;
            border-radius: 8px;
        }}
        .feed-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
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
        }}

        /* Modal */
        .modal-overlay {{
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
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
        .modal-close:hover {{
            color: #ff2442;
        }}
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
        .modal-images img.active {{
            display: block;
        }}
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
        .image-nav button:hover {{
            background: rgba(255,255,255,0.3);
        }}
        .image-nav button:disabled {{
            opacity: 0.3;
            cursor: not-allowed;
        }}
        .image-counter {{
            color: white;
            font-size: 14px;
        }}
        .modal-body {{
            padding: 25px;
        }}
        .modal-title {{
            font-size: 1.4em;
            font-weight: 700;
            margin-bottom: 15px;
            color: #333;
            line-height: 1.4;
        }}
        .modal-desc {{
            font-size: 1em;
            line-height: 1.8;
            color: #555;
            white-space: pre-wrap;
            word-break: break-word;
        }}
        .modal-meta {{
            margin-top: 20px;
            padding-top: 15px;
            border-top: 1px solid #eee;
            font-size: 0.85em;
            color: #999;
        }}
        .modal-meta a {{
            color: #ff2442;
            text-decoration: none;
        }}
        .modal-meta a:hover {{
            text-decoration: underline;
        }}

        /* Keyboard hint */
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
    </style>
</head>
<body>
    <h1>📱 {escape(search_name)}</h1>
    <div class="stats">
        <span>Topics: <strong>{len(by_query)}</strong></span>
        <span>笔记: <strong>{totals.get("unique_feeds", 0)}</strong></span>
        <span>图片: <strong>{totals.get("images_ok", 0)}</strong></span>
    </div>
''']

    # 按 query 分组渲染卡片
    for query, query_items in by_query.items():
        html_parts.append(f'''
    <div class="query-section">
        <div class="query-title">🔍 {escape(query)} ({len(query_items)} 篇)</div>
        <div class="feed-grid">
''')

        for item in query_items:
            feed_id = item.get("feed_id", "")
            title = item.get("title", "无标题")
            item_path = items_dir / feed_id
            images = get_images(item_path)
            thumb = f"items/{feed_id}/images/{images[0]}" if images else ""
            thumb_html = f'<img class="feed-thumb" src="{thumb}" alt="" loading="lazy">' if thumb else '<div class="feed-thumb"></div>'

            html_parts.append(f'''
            <div class="feed-card" onclick="openModal('{feed_id}')">
                {thumb_html}
                <div class="feed-info">
                    <div class="feed-title">{escape(title or "无标题")}</div>
                </div>
            </div>
''')

        html_parts.append('''
        </div>
    </div>
''')

    # Modal 和 JavaScript
    html_parts.append(f'''
    <div class="modal-overlay" id="modal">
        <div class="modal-content">
            <button class="modal-close" onclick="closeModal()">&times;</button>
            <div class="modal-images" id="modal-images"></div>
            <div class="image-nav" id="image-nav" style="display:none;">
                <button onclick="prevImage()">← 上一张</button>
                <span class="image-counter" id="image-counter"></span>
                <button onclick="nextImage()">下一张 →</button>
            </div>
            <div class="modal-body">
                <div class="modal-title" id="modal-title"></div>
                <div class="modal-desc" id="modal-desc"></div>
                <div class="modal-meta" id="modal-meta"></div>
            </div>
        </div>
    </div>

    <div class="keyboard-hint">
        <kbd>←</kbd> <kbd>→</kbd> 切换图片 &nbsp;|&nbsp; <kbd>ESC</kbd> 关闭
    </div>

    <script>
    const feeds = {feeds_json};
    const feedsMap = {{}};
    feeds.forEach(f => feedsMap[f.feed_id] = f);

    let currentFeed = null;
    let currentImageIndex = 0;

    function openModal(feedId) {{
        const feed = feedsMap[feedId];
        if (!feed) return;
        currentFeed = feed;
        currentImageIndex = 0;

        document.getElementById('modal-title').textContent = feed.title;
        document.getElementById('modal-desc').textContent = feed.desc;
        document.getElementById('modal-meta').innerHTML =
            '<a href="' + feed.source_url + '" target="_blank">查看原文 →</a>';

        const imagesContainer = document.getElementById('modal-images');
        imagesContainer.innerHTML = '';
        feed.images.forEach((src, i) => {{
            const img = document.createElement('img');
            img.src = src;
            if (i === 0) img.classList.add('active');
            imagesContainer.appendChild(img);
        }});

        const nav = document.getElementById('image-nav');
        if (feed.images.length > 1) {{
            nav.style.display = 'flex';
            updateImageCounter();
        }} else {{
            nav.style.display = 'none';
        }}

        document.getElementById('modal').classList.add('active');
        document.body.style.overflow = 'hidden';
    }}

    function closeModal() {{
        document.getElementById('modal').classList.remove('active');
        document.body.style.overflow = '';
        currentFeed = null;
    }}

    function updateImageCounter() {{
        if (!currentFeed) return;
        document.getElementById('image-counter').textContent =
            (currentImageIndex + 1) + ' / ' + currentFeed.images.length;
    }}

    function showImage(index) {{
        if (!currentFeed) return;
        const images = document.querySelectorAll('#modal-images img');
        images.forEach((img, i) => {{
            img.classList.toggle('active', i === index);
        }});
        currentImageIndex = index;
        updateImageCounter();
    }}

    function prevImage() {{
        if (!currentFeed || currentFeed.images.length <= 1) return;
        const newIndex = (currentImageIndex - 1 + currentFeed.images.length) % currentFeed.images.length;
        showImage(newIndex);
    }}

    function nextImage() {{
        if (!currentFeed || currentFeed.images.length <= 1) return;
        const newIndex = (currentImageIndex + 1) % currentFeed.images.length;
        showImage(newIndex);
    }}

    // 点击背景关闭
    document.getElementById('modal').addEventListener('click', function(e) {{
        if (e.target === this) closeModal();
    }});

    // 键盘导航
    document.addEventListener('keydown', function(e) {{
        if (!document.getElementById('modal').classList.contains('active')) return;
        if (e.key === 'Escape') closeModal();
        if (e.key === 'ArrowLeft') prevImage();
        if (e.key === 'ArrowRight') nextImage();
    }});
    </script>
</body>
</html>
''')

    html_content = "".join(html_parts)

    if output_path is None:
        output_path = research_dir / "viewer.html"
    else:
        output_path = Path(output_path)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"Generated: {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="生成 XHS Research HTML 浏览器")
    parser.add_argument("research_dir", help="研究结果目录路径")
    parser.add_argument("-o", "--output", help="输出 HTML 文件路径（默认在研究目录下）")
    args = parser.parse_args()

    generate_html(args.research_dir, args.output)


if __name__ == "__main__":
    main()
