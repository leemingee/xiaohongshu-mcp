- 要求每次修改完后,需要帮我格式化 Go 源码文件.
- 测试过程中产生的脚本和build中间文件,如果没有必要,则删除.
- 所有的feature变更,都需要使用分支进行开发.
- 在我未同意之前, 你不能推送到远程.
- 我需要: 1.本地 review; 2.远程 PR review.
- 不要过度设计, 保持代码的简洁和易读.
- 使用中文注释，一定要简洁明了.专业名词可以用英文.

---

## XHS Research Feature (小红书批量研究)

### 目标 (Goal)

实现一个类似 `/wide-research` 的小红书笔记研究工具：

1. 用户输入一个主题描述（如："美股投资"）
2. AI 生成 10 个相关的**中文搜索词**
3. 自动搜索并下载每个搜索词的 Top 30 篇笔记（使用默认综合排序）
4. 保存图片和文字内容到本地
5. 提供 HTML 浏览器方便查看结果（点击直接看，不跳转）

**重要**：
- 搜索词必须是**中文**！小红书是中文平台，英文 query 无法获取有效结果
- 只使用**默认综合排序**，不用花里胡哨的 filter
- 10 topics × 30 posts = **300 篇笔记**

### 已实现 (What's Done)

| 组件 | 状态 | 说明 |
|------|------|------|
| MCP Server | ✅ | 提供 search_feeds, get_feed_detail 等工具 |
| Search + Filters | ✅ | 支持多页搜索、时间/互动量筛选 |
| `xhs_research.py` | ✅ | 批量下载 pipeline，支持 query 文件 |
| 图片下载 | ✅ | 自动下载笔记图片到本地 |
| 内容保存 | ✅ | content.txt 保存标题+正文 |
| HTML Viewer | ✅ | `generate_viewer.py` 生成可浏览的 HTML 页面 |
| AI 生成 Query | ❌ | 待实现（目前需手动创建 query 文件）|

### 存储结构 (Storage)

```
~/Downloads/xhs-research/{search-name}/
├── index.json          # 主索引，包含统计信息
├── run.log             # 执行日志
├── errors.log          # 错误日志
└── items/{feed_id}/
    ├── detail.json     # 完整笔记元数据
    ├── content.txt     # 标题 + 正文
    ├── source.json     # 来源信息（query, filter, URL）
    ├── assets.json     # 图片下载状态
    └── images/         # 下载的图片
```

### 使用方法 (Usage)

```bash
# 1. 确保 MCP Server 运行中
# 2. 创建 query 文件（每行一个中文搜索词）
# 3. 运行研究脚本（默认每个 query 取 30 篇）

python3 leemingee/tools/xhs_research.py \
  --queries queries.txt \
  --search-name "美股研究" \
  --max-pages 2

# 4. 生成 HTML Viewer
python3 leemingee/tools/generate_viewer.py ~/Downloads/xhs-research/美股研究

# 5. 打开浏览器
open ~/Downloads/xhs-research/美股研究/viewer.html
```

### 计划 (Plan)

1. **Phase 1**: 验证现有 pipeline ✅ 已完成
2. **Phase 2**: 实现 HTML Viewer ✅ 已完成 (`generate_viewer.py`)
3. **Phase 3**: 实现 AI 自动生成中文 Query 的 wrapper ⏳ 进行中
4. **Phase 4**: 整合为 `/xhs-research` skill

### 使用 HTML Viewer

```bash
# 生成 HTML 浏览器
python3 leemingee/tools/generate_viewer.py ~/Downloads/xhs-research/{search-name}

# 打开浏览器查看
open ~/Downloads/xhs-research/{search-name}/viewer.html
```

### 运营经验 (Operational Learnings)

**时间预估：**
- 10 topics × 30 posts ≈ 230-300 篇（去重后）
- 每篇约 10 秒（fetch detail + download images）
- 总耗时约 **25-35 分钟**

**长时间任务监控：**
```bash
# 检查进度（每 5-10 分钟）
ls ~/Downloads/xhs-research/{search-name}/items/ | wc -l
tail -5 ~/Downloads/xhs-research/{search-name}/run.log
```

**典型工作流：**
1. 用户给主题描述 → AI 生成 10 个中文搜索词
2. 创建 query 文件 → 运行 `xhs_research.py`（后台）
3. 定期 check 进度（`run.log` 和 items 数量）
4. 完成后生成 viewer → 打开浏览器

**注意事项：**
- MCP Server 必须运行中（`curl localhost:18060/health`）
- 搜索词**必须中文**，英文无效
- 去重机制会减少实际下载数量（正常现象）
- 100% 成功率说明 pipeline 稳定

### 省 Token 技巧 (Cost Saving)

**长任务监控策略：**

这个 research 任务需要 25-35 分钟，Claude 不应该频繁轮询浪费 token。

1. **启动后台任务后，根据预估时间等待：**
   - 10 topics × 30 posts ≈ 250 篇
   - 每篇 ~10 秒 → 总共 ~25 分钟
   - Claude 应该等 20-25 分钟后再 check，不要每 5 分钟 check 一次

2. **一次性等待完成：**
   ```python
   # 用 timeout=1800000 (30分钟) 直接等完成
   # 不要用短 timeout 然后反复 check
   ```

3. **或者让用户自己 check：**
   ```bash
   # Claude 启动任务后告诉用户这些命令，让用户自己看
   ls ~/Downloads/xhs-research/{name}/items/ | wc -l
   tail -5 ~/Downloads/xhs-research/{name}/run.log
   ```

**总结：长任务启动后，要么一次性等完成，要么让用户自己 check，不要反复轮询。**