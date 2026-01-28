package main

import (
	"fmt"
	"strconv"
	"strings"

	"github.com/xpzouying/xiaohongshu-mcp/xiaohongshu"
)

type searchPostFilter struct {
	MinViews    int64
	MinLikes    int64
	MinCollects int64
	MinComments int64
}

func normalizeMaxPages(maxPages int) int {
	if maxPages <= 0 {
		return 1
	}
	if maxPages > 3 {
		return 3
	}
	return maxPages
}

func buildSearchFilters(filters SearchFeedsFilter) (xiaohongshu.FilterOption, searchPostFilter, error) {
	uiFilter := xiaohongshu.FilterOption{}
	postFilter := searchPostFilter{}

	if filters.PublishTime != "" {
		publishTime := filters.PublishTime
		switch publishTime {
		case "最近一周":
			publishTime = "一周内"
		case "最近六个月":
			publishTime = "半年内"
		case "最近一年":
			publishTime = "一年内"
		}

		switch publishTime {
		case "一周内", "半年内", "一年内":
			uiFilter.PublishTime = publishTime
		default:
			return xiaohongshu.FilterOption{}, searchPostFilter{}, fmt.Errorf("无效的发布时间: %s", filters.PublishTime)
		}
	}

	if filters.Views != nil {
		if filters.Views.Min < 0 {
			return xiaohongshu.FilterOption{}, searchPostFilter{}, fmt.Errorf("views.min 不能为负数")
		}
		postFilter.MinViews = filters.Views.Min
	}

	if filters.Interaction != nil {
		if filters.Interaction.MinLikes < 0 ||
			filters.Interaction.MinCollects < 0 ||
			filters.Interaction.MinComments < 0 {
			return xiaohongshu.FilterOption{}, searchPostFilter{}, fmt.Errorf("互动阈值不能为负数")
		}

		postFilter.MinLikes = filters.Interaction.MinLikes
		postFilter.MinCollects = filters.Interaction.MinCollects
		postFilter.MinComments = filters.Interaction.MinComments

		switch filters.Interaction.SortBy {
		case "":
		case "most_liked":
			uiFilter.SortBy = "最多点赞"
		case "most_collected":
			uiFilter.SortBy = "最多收藏"
		case "most_commented":
			uiFilter.SortBy = "最多评论"
		default:
			return xiaohongshu.FilterOption{}, searchPostFilter{}, fmt.Errorf("无效的互动排序: %s", filters.Interaction.SortBy)
		}
	}

	return uiFilter, postFilter, nil
}

func applySearchPostFilter(feeds []xiaohongshu.Feed, filter searchPostFilter) []xiaohongshu.Feed {
	if filter.MinViews <= 0 && filter.MinLikes <= 0 && filter.MinCollects <= 0 && filter.MinComments <= 0 {
		return feeds
	}

	out := make([]xiaohongshu.Feed, 0, len(feeds))
	for _, feed := range feeds {
		interact := feed.NoteCard.InteractInfo
		liked := parseCountValue(interact.LikedCount)
		if filter.MinViews > 0 && liked < filter.MinViews {
			continue
		}
		if filter.MinLikes > 0 && liked < filter.MinLikes {
			continue
		}
		collects := parseCountValue(interact.CollectedCount)
		if filter.MinCollects > 0 && collects < filter.MinCollects {
			continue
		}
		comments := parseCountValue(interact.CommentCount)
		if filter.MinComments > 0 && comments < filter.MinComments {
			continue
		}
		out = append(out, feed)
	}

	return out
}

func parseCountValue(raw string) int64 {
	s := strings.TrimSpace(raw)
	if s == "" {
		return 0
	}
	s = strings.ReplaceAll(s, ",", "")
	s = strings.TrimSuffix(s, "+")

	multiplier := float64(1)
	switch {
	case strings.HasSuffix(s, "万"):
		multiplier = 10000
		s = strings.TrimSuffix(s, "万")
	case strings.HasSuffix(s, "亿"):
		multiplier = 100000000
		s = strings.TrimSuffix(s, "亿")
	case strings.HasSuffix(strings.ToLower(s), "k"):
		multiplier = 1000
		s = strings.TrimSuffix(s, "k")
		s = strings.TrimSuffix(s, "K")
	case strings.HasSuffix(strings.ToLower(s), "m"):
		multiplier = 1000000
		s = strings.TrimSuffix(s, "m")
		s = strings.TrimSuffix(s, "M")
	}

	if s == "" {
		return 0
	}

	value, err := strconv.ParseFloat(s, 64)
	if err != nil {
		return 0
	}

	return int64(value * multiplier)
}
