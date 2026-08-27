from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from src import social_sources
from src.social_sources import (
    SocialPost,
    collect_social_posts,
    fetch_hackernews_posts,
    fetch_ptt_posts,
    fetch_reddit_posts,
    filter_out_news,
    is_news_link,
    looks_like_news_title,
    parse_ptt_index,
)

NOW = datetime(2026, 8, 27, 12, 0, tzinfo=timezone.utc)

PTT_HTML = """
<div class="r-list-container action-bar-margin bbs-screen">
  <div class="r-ent">
    <div class="nrec"><span class="hl f1">爆</span></div>
    <div class="title"><a href="/bbs/MobileComm/M.1.A.html">[心得] Pixel 10 用了一週</a></div>
    <div class="meta"><div class="date"> 8/26</div></div>
  </div>
  <div class="r-ent">
    <div class="nrec"></div>
    <div class="title">(本文已被刪除) [someone]</div>
    <div class="meta"><div class="date"> 8/25</div></div>
  </div>
  <div class="r-ent">
    <div class="nrec"><span class="hl f1">X3</span></div>
    <div class="title"><a href="/bbs/MobileComm/M.2.A.html">[問題] iPhone 電池健康度</a></div>
    <div class="meta"><div class="date"> 8/24</div></div>
  </div>
  <div class="r-ent">
    <div class="nrec"><span class="hl f3">27</span></div>
    <div class="title"><a href="/bbs/MobileComm/M.3.A.html">[討論] 舊文</a></div>
    <div class="meta"><div class="date"> 1/03</div></div>
  </div>
</div>
<div class="btn-group btn-group-paging">
  <a class="btn wide" href="/bbs/MobileComm/index3000.html">&lsaquo; 上頁</a>
</div>
"""


class _FakeResponse:
    def __init__(self, payload: Any = None, text: str = "") -> None:
        self._payload = payload
        self.text = text

    def json(self) -> Any:
        return self._payload


def _post(**overrides: Any) -> SocialPost:
    defaults: dict[str, Any] = {
        "source": "reddit",
        "community": "r/gadgets",
        "title": "Loving my new gadget",
        "body": "",
        "url": None,
        "permalink": "https://www.reddit.com/r/gadgets/comments/1",
        "score": 10,
        "comment_count": 5,
        "created_at": NOW,
    }
    defaults.update(overrides)
    return SocialPost(**defaults)


def test_is_news_link_matches_domains_and_subdomains() -> None:
    assert is_news_link("https://www.reuters.com/tech/story")
    assert is_news_link("https://finance.yahoo.com/quote/NVDA")
    assert is_news_link("https://money.udn.com/money/story/1")
    assert not is_news_link("https://github.com/anthropics/claude-code")
    assert not is_news_link(None)


def test_looks_like_news_title() -> None:
    assert looks_like_news_title("Nvidia stock price hits record")
    assert looks_like_news_title("台積電法說會重點整理")
    assert not looks_like_news_title("Show HN: I built a CLI for my Steam Deck")


def test_filter_out_news_drops_press_coverage() -> None:
    posts = [
        _post(title="My Steam Deck setup", url="https://imgur.com/a/1"),
        _post(title="Report", url="https://www.bloomberg.com/news/articles/1"),
        _post(title="Analyst raises target on AAPL", url=None),
    ]

    kept, dropped = filter_out_news(posts)

    assert [post.title for post in kept] == ["My Steam Deck setup"]
    assert dropped == 2


def test_social_post_engagement_weights_comments_double() -> None:
    assert _post(score=10, comment_count=5).engagement == 20
    assert _post(score=-5, comment_count=0).engagement == 0


def test_fetch_hackernews_posts_normalises_hits(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    def fake_request(url: str, **kwargs: Any) -> _FakeResponse | None:
        calls.append(kwargs["params"])
        if kwargs["params"]["page"] != 0:
            return _FakeResponse({"hits": []})
        return _FakeResponse(
            {
                "hits": [
                    {
                        "objectID": "1",
                        "title": "Show HN: my RTX 5090 rig",
                        "url": "https://example.com/rig",
                        "points": 120,
                        "num_comments": 45,
                        "created_at_i": int(NOW.timestamp()),
                    },
                    {"objectID": "2", "title": "", "created_at_i": int(NOW.timestamp())},
                ]
            }
        )

    monkeypatch.setattr(social_sources, "_request", fake_request)

    posts = fetch_hackernews_posts(tags=("story", "show_hn"), pages=2, now=NOW)

    assert [post.title for post in posts] == ["Show HN: my RTX 5090 rig"]
    assert posts[0].source == "hackernews"
    assert posts[0].score == 120
    assert posts[0].permalink == "https://news.ycombinator.com/item?id=1"
    assert calls[0]["tags"] == "story"
    assert "created_at_i>" in calls[0]["numericFilters"]


def test_fetch_hackernews_posts_survives_transport_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(social_sources, "_request", lambda url, **kwargs: None)

    assert fetch_hackernews_posts(now=NOW) == []


def test_fetch_reddit_posts_filters_stale_and_stickied(monkeypatch: pytest.MonkeyPatch) -> None:
    stale = NOW - timedelta(days=30)
    payload = {
        "data": {
            "children": [
                {
                    "data": {
                        "title": "Switched to a Steam Deck",
                        "selftext": "so good",
                        "subreddit": "SteamDeck",
                        "score": 300,
                        "num_comments": 80,
                        "created_utc": NOW.timestamp(),
                        "permalink": "/r/SteamDeck/comments/1/",
                        "url": "https://www.reddit.com/r/SteamDeck/comments/1/",
                        "is_self": True,
                    }
                },
                {
                    "data": {
                        "title": "Weekly megathread",
                        "stickied": True,
                        "created_utc": NOW.timestamp(),
                        "permalink": "/r/SteamDeck/comments/2/",
                    }
                },
                {
                    "data": {
                        "title": "Old post",
                        "created_utc": stale.timestamp(),
                        "permalink": "/r/SteamDeck/comments/3/",
                    }
                },
            ]
        }
    }
    monkeypatch.setattr(social_sources, "_request", lambda url, **kwargs: _FakeResponse(payload))

    posts = fetch_reddit_posts(("SteamDeck",), days=14, now=NOW)

    assert [post.title for post in posts] == ["Switched to a Steam Deck"]
    assert posts[0].community == "r/SteamDeck"
    assert posts[0].url is None  # self posts keep no external link
    assert posts[0].permalink == "https://www.reddit.com/r/SteamDeck/comments/1/"


def test_fetch_reddit_posts_dedupes_across_listings(monkeypatch: pytest.MonkeyPatch) -> None:
    requested: list[tuple[str, dict[str, Any]]] = []
    payload = {
        "data": {
            "children": [
                {
                    "data": {
                        "id": "abc",
                        "title": "Switched to a Steam Deck",
                        "subreddit": "SteamDeck",
                        "score": 300,
                        "num_comments": 80,
                        "created_utc": NOW.timestamp(),
                        "permalink": "/r/SteamDeck/comments/1/",
                    }
                }
            ]
        }
    }

    def fake_request(url: str, **kwargs: Any) -> _FakeResponse:
        requested.append((url, kwargs["params"]))
        return _FakeResponse(payload)

    monkeypatch.setattr(social_sources, "_request", fake_request)

    posts = fetch_reddit_posts(("SteamDeck",), days=7, now=NOW)

    assert len(posts) == 1
    assert [url for url, _params in requested] == [
        "https://www.reddit.com/r/SteamDeck/top.json",
        "https://www.reddit.com/r/SteamDeck/new.json",
    ]
    assert requested[0][1]["t"] == "week"  # only the "top" listing takes a timeframe
    assert "t" not in requested[1][1]


def test_parse_ptt_index_reads_entries_and_prev_page() -> None:
    posts, prev_path = parse_ptt_index(PTT_HTML, "MobileComm", now=NOW)

    assert [post.title for post in posts] == [
        "[心得] Pixel 10 用了一週",
        "[問題] iPhone 電池健康度",
        "[討論] 舊文",
    ]
    assert posts[0].comment_count == 100  # 爆
    assert posts[1].comment_count == 0  # X3 (negative pushes)
    assert posts[0].permalink == "https://www.ptt.cc/bbs/MobileComm/M.1.A.html"
    assert posts[0].created_at == datetime(2026, 8, 26, tzinfo=timezone.utc)
    assert prev_path == "/bbs/MobileComm/index3000.html"


def test_fetch_ptt_posts_applies_lookback_window(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        social_sources,
        "_request",
        lambda url, **kwargs: _FakeResponse(text=PTT_HTML),
    )

    posts = fetch_ptt_posts(("MobileComm",), days=7, pages=1, now=NOW)

    assert [post.title for post in posts] == [
        "[心得] Pixel 10 用了一週",
        "[問題] iPhone 電池健康度",
    ]
    assert all(post.source == "ptt" for post in posts)


def test_collect_social_posts_dedupes_and_reports_stats(monkeypatch: pytest.MonkeyPatch) -> None:
    duplicate = _post(source="hackernews", community="Hacker News", title="Same title")
    monkeypatch.setattr(
        social_sources,
        "fetch_hackernews_posts",
        lambda **kwargs: [duplicate, duplicate],
    )
    monkeypatch.setattr(
        social_sources,
        "fetch_reddit_posts",
        lambda **kwargs: [_post(title="Reuters piece", url="https://www.reuters.com/x")],
    )
    monkeypatch.setattr(social_sources, "fetch_ptt_posts", lambda **kwargs: [])

    posts, stats = collect_social_posts(days=14, now=NOW)

    assert [post.title for post in posts] == ["Same title"]
    assert stats["posts_collected"] == 3
    assert stats["posts_after_dedupe"] == 2
    assert stats["posts_used"] == 1
    assert stats["news_posts_excluded"] == 1
    assert stats["per_source"] == {"hackernews": 2, "reddit": 1, "ptt": 0}


def test_collect_social_posts_can_disable_sources(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(social_sources, "fetch_hackernews_posts", lambda **kwargs: [_post()])
    monkeypatch.setattr(
        social_sources,
        "fetch_reddit_posts",
        lambda **kwargs: pytest.fail("reddit should not be called"),
    )
    monkeypatch.setattr(
        social_sources,
        "fetch_ptt_posts",
        lambda **kwargs: pytest.fail("ptt should not be called"),
    )

    _posts, stats = collect_social_posts(include_reddit=False, include_ptt=False, now=NOW)

    assert stats["per_source"] == {"hackernews": 1}
