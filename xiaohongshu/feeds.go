package xiaohongshu

import (
	"context"
	"encoding/json"
	"fmt"
	"time"

	"github.com/go-rod/rod"
	"github.com/sirupsen/logrus"
	"github.com/xpzouying/xiaohongshu-mcp/errors"
)

type FeedsListAction struct {
	page *rod.Page
}

func NewFeedsListAction(page *rod.Page) *FeedsListAction {
	pp := page.Timeout(60 * time.Second)

	pp.MustNavigate("https://www.xiaohongshu.com")
	pp.MustWaitDOMStable()

	return &FeedsListAction{page: pp}
}

// GetFeedsList 获取页面的 Feed 列表数据
func (f *FeedsListAction) GetFeedsList(ctx context.Context) ([]Feed, error) {
	page := f.page.Context(ctx)

	time.Sleep(1 * time.Second)

	// 调试: 检查 feed 状态结构
	debugInfo := page.MustEval(`() => {
		const result = {};
		const feed = window.__INITIAL_STATE__?.feed;
		if (!feed) return JSON.stringify({error: 'no feed state'});

		// 检查 feeds 字段
		const feeds = feed.feeds;
		result.feedsType = typeof feeds;
		result.feedsKeys = feeds ? Object.keys(feeds).slice(0, 15) : [];
		result.hasValue = feeds?.value !== undefined;
		result.has_Value = feeds?._value !== undefined;
		result.has_rawValue = feeds?._rawValue !== undefined;

		// 检查 feedsWrapper
		const wrapper = feed.feedsWrapper;
		result.wrapperType = typeof wrapper;
		result.wrapperKeys = wrapper ? Object.keys(wrapper).slice(0, 15) : [];

		// 尝试不同路径
		const paths = [
			{name: 'feeds.value', data: feeds?.value},
			{name: 'feeds._value', data: feeds?._value},
			{name: 'feeds._rawValue', data: feeds?._rawValue},
			{name: 'feedsWrapper', data: wrapper},
			{name: 'feedsWrapper.value', data: wrapper?.value},
			{name: 'feedsWrapper._value', data: wrapper?._value},
		];
		for (const p of paths) {
			if (p.data && Array.isArray(p.data)) {
				result[p.name + '_len'] = p.data.length;
				if (p.data.length > 0) {
					result[p.name + '_first_keys'] = Object.keys(p.data[0]).slice(0, 10);
				}
			} else if (p.data && typeof p.data === 'object') {
				result[p.name + '_keys'] = Object.keys(p.data).slice(0, 10);
			}
		}

		return JSON.stringify(result);
	}`).String()
	logrus.Debugf("feeds state: %s", debugInfo)

	result := page.MustEval(`() => {
		if (window.__INITIAL_STATE__ &&
		    window.__INITIAL_STATE__.feed &&
		    window.__INITIAL_STATE__.feed.feeds) {
			const feeds = window.__INITIAL_STATE__.feed.feeds;
			// 优先使用 _rawValue (非 Proxy 的原始数据)
			const feedsData = feeds._rawValue || feeds._value || feeds.value;
			if (feedsData) {
				const seen = new WeakSet();
				try {
					return JSON.stringify(feedsData, (key, value) => {
						if (typeof value === "object" && value !== null) {
							if (seen.has(value)) return undefined;
							seen.add(value);
						}
						return value;
					});
				} catch(e) {
					return "ERR:" + e.message;
				}
			}
		}
		return "";
	}`).String()

	if result == "" {
		return nil, errors.ErrNoFeeds
	}

	var feeds []Feed
	if err := json.Unmarshal([]byte(result), &feeds); err != nil {
		return nil, fmt.Errorf("failed to unmarshal feeds: %w", err)
	}

	return feeds, nil
}
