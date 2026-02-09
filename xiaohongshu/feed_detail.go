package xiaohongshu

import (
	"context"
	"encoding/json"
	"fmt"
	"math/rand"
	"strings"
	"time"

	"github.com/avast/retry-go/v4"
	"github.com/go-rod/rod"
	"github.com/go-rod/rod/lib/proto"
	"github.com/sirupsen/logrus"
)

// ========== 数据结构 ==========

type CommentLoadConfig struct {
	ClickMoreReplies    bool
	MaxRepliesThreshold int
	MaxCommentItems     int
	ScrollSpeed         string
}

func DefaultCommentLoadConfig() CommentLoadConfig {
	return CommentLoadConfig{
		ClickMoreReplies:    false,
		MaxRepliesThreshold: 10,
		MaxCommentItems:     0,
		ScrollSpeed:         "normal",
	}
}

type FeedDetailAction struct {
	page *rod.Page
}

func NewFeedDetailAction(page *rod.Page) *FeedDetailAction {
	return &FeedDetailAction{page: page}
}

// ========== 主要业务逻辑 ==========

func (f *FeedDetailAction) GetFeedDetail(ctx context.Context, feedID, xsecToken string, loadAllComments bool, config CommentLoadConfig) (*FeedDetailResponse, error) {
	return f.GetFeedDetailWithConfig(ctx, feedID, xsecToken, loadAllComments, config)
}

func (f *FeedDetailAction) GetFeedDetailWithConfig(ctx context.Context, feedID, xsecToken string, loadAllComments bool, config CommentLoadConfig) (*FeedDetailResponse, error) {
	page := f.page.Context(ctx).Timeout(10 * time.Minute)

	logrus.Infof("获取笔记详情: feedID=%s", feedID)
	logrus.Infof("配置: 点击更多=%v, 回复阈值=%d, 最大评论数=%d, 滚动速度=%s",
		config.ClickMoreReplies, config.MaxRepliesThreshold, config.MaxCommentItems, config.ScrollSpeed)

	// 方案1: 通过 Vue Router push 导航 + 拦截 API 响应
	result, err := f.fetchNoteViaNavigateAndCapture(page, feedID, xsecToken)
	if err != nil {
		logrus.Warnf("导航+拦截方式失败: %v，尝试点击方式", err)
		// 方案2: 回退到首页点击笔记卡片方式
		result, err = f.fetchNoteViaClickAndCapture(page, feedID, xsecToken)
		if err != nil {
			logrus.Warnf("点击捕获方式失败: %v", err)
			return nil, err
		}
	}

	return result, nil
}

// fetchNoteViaNavigateAndCapture 通过 Vue Router push 导航到笔记页面，拦截 API 响应
// 先确保页面在 XHS 域名下（SPA 已加载），然后用 $router.push 触发内部导航
func (f *FeedDetailAction) fetchNoteViaNavigateAndCapture(page *rod.Page, feedID, xsecToken string) (*FeedDetailResponse, error) {
	logrus.Infof("通过 Vue Router 导航获取笔记详情: feedID=%s", feedID)

	// 确保页面在 XHS 域名下
	currentURL := page.MustEval(`() => location.href`).String()
	if !strings.Contains(currentURL, "xiaohongshu.com") {
		page.MustNavigate("https://www.xiaohongshu.com")
		page.MustWaitDOMStable()
		sleepRandom(500, 1000)
	}

	// 设置 fetch/XHR 拦截器 + 通过 Vue Router 导航（带 xsec_token）
	apiResult := page.MustEval(`(feedID, xsecToken) => {
		return new Promise(async (resolve) => {
			const captured = { urls: [], response: null };
			const origFetch = window.fetch;
			const origOpen = XMLHttpRequest.prototype.open;
			const origSend = XMLHttpRequest.prototype.send;
			const isFeedAPI = (url) => url.includes('/api/sns/web/v1/feed') || url.includes('/api/sns/web/v1/note');

			// 拦截 fetch
			window.fetch = function(...args) {
				const result = origFetch.apply(this, args);
				let url = typeof args[0] === 'string' ? args[0] : (args[0] instanceof Request ? args[0].url : '');
				if (url.includes('/api/')) {
					captured.urls.push('f:' + url.substring(0, 120));
					if (isFeedAPI(url)) {
						result.then(r => r.clone().text())
						      .then(t => { if (t.length > 10 && !captured.response) captured.response = t; })
						      .catch(() => {});
					}
				}
				return result;
			};

			// 拦截 XHR
			XMLHttpRequest.prototype.open = function(m, url, ...r) { this.__u = url; return origOpen.call(this, m, url, ...r); };
			XMLHttpRequest.prototype.send = function(body) {
				const u = this.__u || '';
				if (u.includes('/api/')) {
					captured.urls.push('x:' + u.substring(0, 120));
					if (isFeedAPI(u)) {
						this.addEventListener('readystatechange', function() {
							if (this.readyState === 4) {
								try {
									let text = '';
									try { text = this.responseText; } catch(e) {
										text = typeof this.response === 'string' ? this.response : JSON.stringify(this.response);
									}
									if (text && text.length > 10 && !captured.response) captured.response = text;
								} catch(e) {}
							}
						});
					}
				}
				return origSend.call(this, body);
			};

			// Vue Router SPA 内部导航
			try {
				const app = document.querySelector('#app')?.__vue_app__;
				if (app && app.config.globalProperties.$router) {
					app.config.globalProperties.$router.push({
						path: '/explore/' + feedID,
						query: { xsec_source: 'pc_feed', xsec_token: xsecToken }
					});
				}
			} catch(e) {
				captured.routerError = e.message;
			}

			// 等待 API 响应（最多 10 秒）
			for (let i = 0; i < 100; i++) {
				await new Promise(r => setTimeout(r, 100));
				if (captured.response) break;
			}

			// 恢复拦截器
			window.fetch = origFetch;
			XMLHttpRequest.prototype.open = origOpen;
			XMLHttpRequest.prototype.send = origSend;

			if (captured.response) resolve(captured.response);
			else resolve(JSON.stringify({
				error: 'no_feed_response',
				capturedURLs: captured.urls || []
			}));
		});
	}`, feedID, xsecToken).String()

	logrus.Infof("API 拦截结果长度: %d", len(apiResult))
	if len(apiResult) > 500 {
		logrus.Infof("API 拦截结果 (前 500): %s", apiResult[:500])
	} else {
		logrus.Infof("API 拦截结果: %s", apiResult)
	}

	// 关闭弹窗（Vue Router push 打开了笔记详情弹窗）
	page.MustEval(`() => {
		try {
			const app = document.querySelector('#app')?.__vue_app__;
			if (app && app.config.globalProperties.$router) {
				app.config.globalProperties.$router.back();
			}
		} catch(e) {}
	}`)
	sleepRandom(300, 500)

	return f.parseAPIResponse(apiResult, feedID)
}

// fetchNoteViaClickAndCapture 通过点击笔记卡片触发 XHS 内部 API 请求，拦截捕获响应
// 适用于首页已有笔记卡片的场景（回退方案）
func (f *FeedDetailAction) fetchNoteViaClickAndCapture(page *rod.Page, feedID, xsecToken string) (*FeedDetailResponse, error) {
	logrus.Info("通过拦截 XHS 内部 API 调用获取笔记详情")

	// 先关闭可能存在的弹窗（上一次调用遗留）
	page.MustEval(`() => {
		const closeBtn = document.querySelector('.close-circle, .note-detail-mask, [class*="close"]');
		if (closeBtn) closeBtn.click();
	}`)
	page.MustEval(`() => document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))`)
	sleepRandom(300, 500)

	// 设置 fetch/XHR 拦截器（只捕获 feed 详情 API）
	page.MustEval(`() => {
		window.__xhsCaptured = { urls: [], response: null };
		const orig = { fetch: window.fetch, open: XMLHttpRequest.prototype.open, send: XMLHttpRequest.prototype.send };
		window.__xhsOrig = orig;

		const isFeedAPI = (url) => url.includes('/api/sns/web/v1/feed') || url.includes('/api/sns/web/v1/note');

		window.fetch = function(...args) {
			const result = orig.fetch.apply(this, args);
			let url = typeof args[0] === 'string' ? args[0] : (args[0] instanceof Request ? args[0].url : '');
			if (url.includes('/api/')) {
				window.__xhsCaptured.urls.push('f:' + url.substring(0, 120));
				if (isFeedAPI(url)) {
					result.then(r => r.clone().text())
					      .then(t => { if (t.length > 100) window.__xhsCaptured.response = t; })
					      .catch(() => {});
				}
			}
			return result;
		};
		XMLHttpRequest.prototype.open = function(m, url, ...r) { this.__u = url; return orig.open.call(this, m, url, ...r); };
		XMLHttpRequest.prototype.send = function(body) {
			const u = this.__u || '';
			if (u.includes('/api/')) {
				window.__xhsCaptured.urls.push('x:' + u.substring(0, 120));
				if (isFeedAPI(u)) {
					this.addEventListener('load', function() {
						if ((this.responseText||'').length > 100) window.__xhsCaptured.response = this.responseText;
					});
				}
			}
			return orig.send.call(this, body);
		};
	}`)

	// 找到笔记卡片并点击
	noteCardSelector := fmt.Sprintf(`a[href*="%s"]`, feedID)
	el, err := page.Timeout(5 * time.Second).Element(noteCardSelector)
	if err != nil {
		logrus.Warnf("未找到目标笔记卡片 %s，尝试第一个", feedID)
		el, err = page.Timeout(5 * time.Second).Element(`a[href*="/explore/"]`)
	}

	if err != nil {
		f.restoreInterceptors(page)
		return nil, fmt.Errorf("页面上没有可点击的笔记卡片: %w", err)
	}

	// 移除 href 防止页面导航，用 Rod 原生可信点击
	el.MustEval(`() => {
		this.__origHref = this.getAttribute('href');
		this.removeAttribute('href');
	}`)

	section, sErr := el.Parent()
	if sErr == nil {
		section.MustScrollIntoView()
		sleepRandom(200, 400)
		if clickErr := section.Click(proto.InputMouseButtonLeft, 1); clickErr != nil {
			logrus.Warnf("点击 section 失败: %v，尝试点击 a", clickErr)
			el.MustScrollIntoView()
			el.Click(proto.InputMouseButtonLeft, 1)
		}
	} else {
		el.MustScrollIntoView()
		sleepRandom(200, 400)
		el.Click(proto.InputMouseButtonLeft, 1)
	}

	// 恢复 href
	el.MustEval(`() => {
		if (this.__origHref) this.setAttribute('href', this.__origHref);
	}`)

	// 等待 feed API 响应
	apiResult := page.MustEval(`() => {
		return new Promise(async (resolve) => {
			for (let i = 0; i < 100; i++) {
				await new Promise(r => setTimeout(r, 100));
				if (window.__xhsCaptured && window.__xhsCaptured.response) break;
			}
			const cap = window.__xhsCaptured || {};
			if (window.__xhsOrig) {
				try { window.fetch = window.__xhsOrig.fetch; } catch(e) {}
				try { XMLHttpRequest.prototype.open = window.__xhsOrig.open; } catch(e) {}
				try { XMLHttpRequest.prototype.send = window.__xhsOrig.send; } catch(e) {}
			}
			delete window.__xhsCaptured;
			delete window.__xhsOrig;
			if (cap.response) resolve(cap.response);
			else resolve(JSON.stringify({
				error: 'no_feed_response',
				capturedURLs: cap.urls || []
			}));
		});
	}`).String()

	logrus.Infof("API 拦截结果长度: %d", len(apiResult))
	if len(apiResult) > 500 {
		logrus.Infof("API 拦截结果 (前 500): %s", apiResult[:500])
	} else {
		logrus.Infof("API 拦截结果: %s", apiResult)
	}

	// 关闭笔记弹窗
	page.MustEval(`() => document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))`)
	sleepRandom(300, 500)

	return f.parseAPIResponse(apiResult, feedID)
}

// restoreInterceptors 恢复被拦截的 fetch/XHR
func (f *FeedDetailAction) restoreInterceptors(page *rod.Page) {
	page.MustEval(`() => {
		if (window.__xhsOrig) {
			try { window.fetch = window.__xhsOrig.fetch; } catch(e) {}
			try { XMLHttpRequest.prototype.open = window.__xhsOrig.open; } catch(e) {}
			try { XMLHttpRequest.prototype.send = window.__xhsOrig.send; } catch(e) {}
		}
		delete window.__xhsCaptured;
		delete window.__xhsOrig;
	}`)
}

// parseSSRNoteDetail 解析 SSR 渲染的笔记详情（__INITIAL_STATE__ 中的 camelCase 数据）
func (f *FeedDetailAction) parseSSRNoteDetail(ssrJSON string, feedID string) (*FeedDetailResponse, error) {
	var noteData struct {
		NoteID     string `json:"noteId"`
		Title      string `json:"title"`
		Desc       string `json:"desc"`
		Type       string `json:"type"`
		Time       int64  `json:"time"`
		IPLocation string `json:"ipLocation"`
		ImageList  []struct {
			Width           int    `json:"width"`
			Height          int    `json:"height"`
			URLDefault      string `json:"urlDefault"`
			URLPre          string `json:"urlPre"`
			LivePhoto       bool   `json:"livePhoto,omitempty"`
			URLDefaultSnake string `json:"url_default"`
			URLPreSnake     string `json:"url_pre"`
		} `json:"imageList"`
		User struct {
			UserID   string `json:"userId"`
			Nickname string `json:"nickname"`
			NickName string `json:"nickName"`
			Avatar   string `json:"avatar"`
		} `json:"user"`
		InteractInfo struct {
			Liked          bool   `json:"liked"`
			LikedCount     string `json:"likedCount"`
			SharedCount    string `json:"sharedCount"`
			CommentCount   string `json:"commentCount"`
			CollectedCount string `json:"collectedCount"`
			Collected      bool   `json:"collected"`
		} `json:"interactInfo"`
	}

	if err := json.Unmarshal([]byte(ssrJSON), &noteData); err != nil {
		return nil, fmt.Errorf("SSR 数据解析失败: %w", err)
	}

	var images []DetailImageInfo
	for _, img := range noteData.ImageList {
		urlDef := img.URLDefault
		if urlDef == "" {
			urlDef = img.URLDefaultSnake
		}
		urlPre := img.URLPre
		if urlPre == "" {
			urlPre = img.URLPreSnake
		}
		images = append(images, DetailImageInfo{
			Width:      img.Width,
			Height:     img.Height,
			URLDefault: urlDef,
			URLPre:     urlPre,
			LivePhoto:  img.LivePhoto,
		})
	}

	nickname := noteData.User.Nickname
	if nickname == "" {
		nickname = noteData.User.NickName
	}

	note := FeedDetail{
		NoteID:     noteData.NoteID,
		Title:      noteData.Title,
		Desc:       noteData.Desc,
		Type:       noteData.Type,
		Time:       noteData.Time,
		IPLocation: noteData.IPLocation,
		User: User{
			UserID:   noteData.User.UserID,
			Nickname: nickname,
			Avatar:   noteData.User.Avatar,
		},
		InteractInfo: InteractInfo{
			Liked:          noteData.InteractInfo.Liked,
			LikedCount:     noteData.InteractInfo.LikedCount,
			SharedCount:    noteData.InteractInfo.SharedCount,
			CommentCount:   noteData.InteractInfo.CommentCount,
			CollectedCount: noteData.InteractInfo.CollectedCount,
			Collected:      noteData.InteractInfo.Collected,
		},
		ImageList: images,
	}
	if note.NoteID == "" {
		note.NoteID = feedID
	}

	logrus.Infof("SSR 获取成功: title=%q, desc_len=%d, images=%d",
		note.Title, len(note.Desc), len(note.ImageList))

	return &FeedDetailResponse{Note: note}, nil
}

// parseAPIResponse 解析 XHS API 响应（snake_case 字段）
func (f *FeedDetailAction) parseAPIResponse(apiResult string, feedID string) (*FeedDetailResponse, error) {
	var raw map[string]json.RawMessage
	if err := json.Unmarshal([]byte(apiResult), &raw); err != nil {
		return nil, fmt.Errorf("API 响应解析失败: %w", err)
	}

	// 检查错误
	if errMsg, ok := raw["error"]; ok {
		var errStr string
		json.Unmarshal(errMsg, &errStr)
		return nil, fmt.Errorf("API 错误: %s", errStr)
	}

	var apiResp struct {
		Code    int    `json:"code"`
		Success bool   `json:"success"`
		Msg     string `json:"msg"`
		Data    struct {
			Items []struct {
				ID       string          `json:"id"`
				NoteCard json.RawMessage `json:"note_card"`
			} `json:"items"`
		} `json:"data"`
	}
	if err := json.Unmarshal([]byte(apiResult), &apiResp); err != nil {
		return nil, fmt.Errorf("API 结构解析失败: %w", err)
	}

	// 300031 = 笔记已删除或不可用
	if apiResp.Code == 300031 {
		return nil, fmt.Errorf("笔记不可用(已删除): code=%d, msg=%s", apiResp.Code, apiResp.Msg)
	}

	if !apiResp.Success && apiResp.Code != 0 {
		return nil, fmt.Errorf("API 返回错误: code=%d, msg=%s", apiResp.Code, apiResp.Msg)
	}

	if len(apiResp.Data.Items) == 0 {
		return nil, fmt.Errorf("API 返回空数据")
	}

	logrus.Infof("note_card 原始 (前 500): %s", string(apiResp.Data.Items[0].NoteCard)[:min(500, len(apiResp.Data.Items[0].NoteCard))])

	// 解析 note_card（XHS API 返回 snake_case）
	var noteCard struct {
		NoteID     string `json:"note_id"`
		Title      string `json:"title"`
		Desc       string `json:"desc"`
		Type       string `json:"type"`
		Time       int64  `json:"time"`
		IPLocation string `json:"ip_location"`
		ImageList  []struct {
			Width      int    `json:"width"`
			Height     int    `json:"height"`
			URLDefault string `json:"url_default"`
			URLPre     string `json:"url_pre"`
			LivePhoto  bool   `json:"live_photo,omitempty"`
		} `json:"image_list"`
		User struct {
			UserID   string `json:"user_id"`
			Nickname string `json:"nickname"`
			NickName string `json:"nick_name"`
			Avatar   string `json:"avatar"`
		} `json:"user"`
		InteractInfo struct {
			Liked          bool   `json:"liked"`
			LikedCount     string `json:"liked_count"`
			ShareCount     string `json:"share_count"`
			CommentCount   string `json:"comment_count"`
			CollectedCount string `json:"collected_count"`
			Collected      bool   `json:"collected"`
		} `json:"interact_info"`
	}
	if err := json.Unmarshal(apiResp.Data.Items[0].NoteCard, &noteCard); err != nil {
		return nil, fmt.Errorf("note_card 解析失败: %w", err)
	}

	// 映射 snake_case -> Go types
	var images []DetailImageInfo
	for _, img := range noteCard.ImageList {
		images = append(images, DetailImageInfo{
			Width:      img.Width,
			Height:     img.Height,
			URLDefault: img.URLDefault,
			URLPre:     img.URLPre,
			LivePhoto:  img.LivePhoto,
		})
	}

	nickname := noteCard.User.Nickname
	if nickname == "" {
		nickname = noteCard.User.NickName
	}

	note := FeedDetail{
		NoteID:     noteCard.NoteID,
		Title:      noteCard.Title,
		Desc:       noteCard.Desc,
		Type:       noteCard.Type,
		Time:       noteCard.Time,
		IPLocation: noteCard.IPLocation,
		User: User{
			UserID:   noteCard.User.UserID,
			Nickname: nickname,
			Avatar:   noteCard.User.Avatar,
		},
		InteractInfo: InteractInfo{
			Liked:          noteCard.InteractInfo.Liked,
			LikedCount:     noteCard.InteractInfo.LikedCount,
			SharedCount:    noteCard.InteractInfo.ShareCount,
			CommentCount:   noteCard.InteractInfo.CommentCount,
			CollectedCount: noteCard.InteractInfo.CollectedCount,
			Collected:      noteCard.InteractInfo.Collected,
		},
		ImageList: images,
	}
	if note.NoteID == "" {
		note.NoteID = apiResp.Data.Items[0].ID
	}
	if note.NoteID == "" {
		note.NoteID = feedID
	}

	logrus.Infof("API 获取成功: title=%q, desc_len=%d, images=%d",
		note.Title, len(note.Desc), len(note.ImageList))

	return &FeedDetailResponse{Note: note}, nil
}

// ========== 共享工具函数（comment_feed.go, like_favorite.go 也用） ==========

func makeFeedDetailURL(feedID, xsecToken string) string {
	return fmt.Sprintf("https://www.xiaohongshu.com/explore/%s?xsec_token=%s&xsec_source=pc_feed", feedID, xsecToken)
}

// checkPageAccessible 检查笔记页面是否可访问（已删除、违规等）
func checkPageAccessible(page *rod.Page) error {
	time.Sleep(500 * time.Millisecond)

	wrapperEl, err := page.Timeout(2 * time.Second).Element(".access-wrapper, .error-wrapper, .not-found-wrapper, .blocked-wrapper")
	if err != nil {
		return nil
	}

	text, err := wrapperEl.Text()
	if err != nil {
		return nil
	}

	keywords := []string{
		"当前笔记暂时无法浏览", "该内容因违规已被删除", "该笔记已被删除",
		"内容不存在", "笔记不存在", "已失效", "私密笔记",
		"仅作者可见", "因用户设置，你无法查看", "因违规无法查看",
	}
	for _, kw := range keywords {
		if strings.Contains(text, kw) {
			logrus.Warnf("笔记不可访问: %s", kw)
			return fmt.Errorf("笔记不可访问: %s", kw)
		}
	}

	trimmedText := strings.TrimSpace(text)
	if trimmedText != "" {
		logrus.Warnf("笔记不可访问（未知原因）: %s", trimmedText)
		return fmt.Errorf("笔记不可访问: %s", trimmedText)
	}

	return nil
}

// scrollToCommentsArea 滚动到评论区
func scrollToCommentsArea(page *rod.Page) {
	logrus.Info("滚动到评论区...")
	if el, err := page.Timeout(2 * time.Second).Element(".comments-container"); err == nil {
		el.MustScrollIntoView()
	}
	time.Sleep(500 * time.Millisecond)
	// 触发一次小滚动，激活懒加载
	page.MustEval(`(delta) => {
		let target = document.querySelector('.note-scroller')
			|| document.querySelector('.interaction-container')
			|| document.documentElement;
		target.dispatchEvent(new WheelEvent('wheel', {
			deltaY: delta, deltaMode: 0, bubbles: true, cancelable: true, view: window
		}));
	}`, 100)
}

// checkEndContainer 检查是否到达评论底部（THE END）
func checkEndContainer(page *rod.Page) bool {
	var result bool
	retry.Do(
		func() error {
			endEl, err := page.Timeout(2 * time.Second).Element(".end-container")
			if err != nil {
				result = false
				return nil
			}
			text, err := endEl.Text()
			if err != nil {
				result = false
				return nil
			}
			textUpper := strings.ToUpper(strings.TrimSpace(text))
			result = strings.Contains(textUpper, "THE END") || strings.Contains(textUpper, "THEEND")
			return nil
		},
		retry.Attempts(3),
		retry.Delay(100*time.Millisecond),
	)
	return result
}

// getCommentCount 获取当前已加载的评论数量
func getCommentCount(page *rod.Page) int {
	var result int
	retry.Do(
		func() error {
			elements, err := page.Timeout(2 * time.Second).Elements(".parent-comment")
			if err != nil {
				return err
			}
			result = len(elements)
			return nil
		},
		retry.Attempts(3),
		retry.Delay(100*time.Millisecond),
	)
	return result
}

// ========== 内部工具函数 ==========

func sleepRandom(minMs, maxMs int) {
	if maxMs <= minMs {
		time.Sleep(time.Duration(minMs) * time.Millisecond)
		return
	}
	delay := time.Duration(minMs+rand.Intn(maxMs-minMs)) * time.Millisecond
	time.Sleep(delay)
}
