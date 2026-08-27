"""Collect product chatter from public community platforms.

Design rules for this module:

* **Communities only, never news.**  Every source here is a discussion board
  (Hacker News, Reddit, PTT).  Links that point at a news outlet, and posts
  whose title reads like press coverage, are dropped before they can influence
  any score — the signal we want is "what are people actually using / buying",
  not "what did the media publish".
* **Best effort.**  A single unreachable source degrades the snapshot instead
  of failing the pipeline.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Sequence
from urllib.parse import urlsplit

import requests

LOGGER = logging.getLogger(__name__)

HACKERNEWS_SEARCH_URL = "https://hn.algolia.com/api/v1/search_by_date"
REDDIT_LISTING_URL_TEMPLATE = "https://www.reddit.com/r/{subreddit}/{listing}.json"
PTT_BOARD_URL_TEMPLATE = "https://www.ptt.cc/bbs/{board}/index.html"
PTT_BASE_URL = "https://www.ptt.cc"

USER_AGENT = "ValuSight/0.1 (social trend collector; +https://github.com/Felixqaq/ValuSight)"
RETRY_DELAYS_SECONDS: tuple[float, ...] = (1.0, 2.0, 4.0)
DEFAULT_REQUEST_TIMEOUT_SECONDS = 20
# Reddit's "top of week" listing and a couple of PTT index pages both reach back
# about a week.  Keeping the default lookback inside that range matters: momentum
# compares the hot window against the baseline window, and a baseline the sources
# cannot actually cover would make every product look like it is exploding.
DEFAULT_LOOKBACK_DAYS = 7

DEFAULT_HACKERNEWS_TAGS: tuple[str, ...] = ("story", "show_hn")
DEFAULT_HACKERNEWS_PAGES = 2
DEFAULT_HACKERNEWS_HITS_PER_PAGE = 200
DEFAULT_HACKERNEWS_MIN_POINTS = 10

DEFAULT_SUBREDDITS: tuple[str, ...] = (
    "gadgets",
    "hardware",
    "buildapc",
    "LocalLLaMA",
    "ChatGPT",
    "ClaudeAI",
    "apple",
    "Android",
    "GooglePixel",
    "SteamDeck",
    "NintendoSwitch",
    "ElectricVehicles",
    "selfhosted",
    "headphones",
)
DEFAULT_REDDIT_TIMEFRAME = "week"
DEFAULT_REDDIT_LIMIT = 100
# "top" surfaces what the community rallied around, "new" keeps the last few days
# from being under-sampled just because fresh posts had less time to collect votes.
DEFAULT_REDDIT_LISTINGS: tuple[str, ...] = ("top", "new")

DEFAULT_PTT_BOARDS: tuple[str, ...] = (
    "MobileComm",
    "PC_Shopping",
    "nb-shopping",
    "Headphone",
)
DEFAULT_PTT_PAGES = 5

# Domains that publish journalism rather than host discussion.  Anything linking
# here is treated as news and excluded from the buzz signal.
NEWS_DOMAINS: frozenset[str] = frozenset(
    {
        "apnews.com",
        "arstechnica.com",
        "barrons.com",
        "bbc.co.uk",
        "bbc.com",
        "bloomberg.com",
        "businessinsider.com",
        "chinatimes.com",
        "cna.com.tw",
        "cnbc.com",
        "cnn.com",
        "digitimes.com",
        "digitimes.com.tw",
        "economist.com",
        "engadget.com",
        "ettoday.net",
        "forbes.com",
        "fortune.com",
        "ft.com",
        "gizmodo.com",
        "ithome.com.tw",
        "ltn.com.tw",
        "marketwatch.com",
        "money.udn.com",
        "nikkei.com",
        "nytimes.com",
        "reuters.com",
        "seekingalpha.com",
        "technews.tw",
        "techcrunch.com",
        "theguardian.com",
        "theverge.com",
        "tomshardware.com",
        "udn.com",
        "wsj.com",
        "yahoo.com",
        "zdnet.com",
    }
)

# Titles that read like press coverage / financial reporting rather than a
# first-hand community post.
NEWS_TITLE_MARKERS: tuple[str, ...] = (
    "press release",
    "reports q1",
    "reports q2",
    "reports q3",
    "reports q4",
    "earnings call",
    "stock price",
    "share price",
    "analyst",
    "財報",
    "法說會",
    "營收創新高",
    "分析師",
    "外資目標價",
    "新聞",
    "快訊",
)

PTT_ENTRY_PATTERN = re.compile(
    r'<div class="r-ent">.*?'
    r'<div class="nrec">(?:<span[^>]*>(?P<push>[^<]*)</span>)?.*?'
    r'<div class="title">\s*(?:<a href="(?P<href>[^"]+)">(?P<title>.*?)</a>)?.*?'
    r'<div class="date">(?P<date>[^<]*)</div>',
    re.DOTALL,
)
PTT_PREV_PAGE_PATTERN = re.compile(r'<a class="btn wide" href="([^"]+)">&lsaquo;\s*上頁</a>')
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class SocialPost:
    """A single community post, normalised across platforms."""

    source: str
    community: str
    title: str
    body: str
    url: str | None
    permalink: str
    score: int
    comment_count: int
    created_at: datetime

    @property
    def engagement(self) -> int:
        return max(0, self.score) + 2 * max(0, self.comment_count)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "community": self.community,
            "title": self.title,
            "url": self.url,
            "permalink": self.permalink,
            "score": self.score,
            "comment_count": self.comment_count,
            "created_at": self.created_at.isoformat(),
        }


def _session_or_default(session: requests.Session | None) -> requests.Session:
    if session is not None:
        return session
    created = requests.Session()
    created.headers.update({"User-Agent": USER_AGENT})
    return created


def _request(
    url: str,
    *,
    session: requests.Session | None = None,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    cookies: dict[str, str] | None = None,
    timeout: int = DEFAULT_REQUEST_TIMEOUT_SECONDS,
) -> requests.Response | None:
    client = _session_or_default(session)
    request_headers = {"User-Agent": USER_AGENT}
    if headers:
        request_headers.update(headers)

    for attempt, delay in enumerate((0.0, *RETRY_DELAYS_SECONDS)):
        if delay:
            time.sleep(delay)
        try:
            response = client.get(
                url,
                params=params,
                headers=request_headers,
                cookies=cookies,
                timeout=timeout,
            )
            response.raise_for_status()
            return response
        except Exception as exc:  # noqa: BLE001 - any transport error is retryable
            LOGGER.warning("Request to %s failed (attempt %s): %s", url, attempt + 1, exc)
    return None


def _cutoff(days: int, *, now: datetime | None = None) -> datetime:
    reference = now or datetime.now(timezone.utc)
    return reference - timedelta(days=days)


def _domain_of(url: str | None) -> str | None:
    if not url:
        return None
    host = urlsplit(url).netloc.lower()
    if not host:
        return None
    return host[4:] if host.startswith("www.") else host


def is_news_link(url: str | None) -> bool:
    domain = _domain_of(url)
    if domain is None:
        return False
    return any(domain == news or domain.endswith(f".{news}") for news in NEWS_DOMAINS)


def looks_like_news_title(title: str) -> bool:
    lowered = title.lower()
    return any(marker in lowered for marker in NEWS_TITLE_MARKERS)


def filter_out_news(posts: Iterable[SocialPost]) -> tuple[list[SocialPost], int]:
    """Drop press coverage; return the community-only posts and the drop count."""
    kept: list[SocialPost] = []
    dropped = 0
    for post in posts:
        if is_news_link(post.url) or looks_like_news_title(post.title):
            dropped += 1
            continue
        kept.append(post)
    return kept, dropped


def _strip_html(value: str) -> str:
    return HTML_TAG_PATTERN.sub("", value).replace("&nbsp;", " ").strip()


def fetch_hackernews_posts(
    *,
    days: int = DEFAULT_LOOKBACK_DAYS,
    tags: Sequence[str] = DEFAULT_HACKERNEWS_TAGS,
    pages: int = DEFAULT_HACKERNEWS_PAGES,
    hits_per_page: int = DEFAULT_HACKERNEWS_HITS_PER_PAGE,
    min_points: int = DEFAULT_HACKERNEWS_MIN_POINTS,
    session: requests.Session | None = None,
    now: datetime | None = None,
) -> list[SocialPost]:
    cutoff = _cutoff(days, now=now)
    cutoff_epoch = int(cutoff.timestamp())
    seen_ids: set[str] = set()
    posts: list[SocialPost] = []

    for tag in tags:
        for page in range(pages):
            response = _request(
                HACKERNEWS_SEARCH_URL,
                session=session,
                params={
                    "tags": tag,
                    "numericFilters": f"created_at_i>{cutoff_epoch},points>={min_points}",
                    "hitsPerPage": hits_per_page,
                    "page": page,
                },
            )
            if response is None:
                break

            hits = response.json().get("hits", [])
            if not hits:
                break

            for hit in hits:
                object_id = str(hit.get("objectID") or "")
                title = str(hit.get("title") or hit.get("story_title") or "").strip()
                created_at_i = hit.get("created_at_i")
                if not object_id or not title or created_at_i is None or object_id in seen_ids:
                    continue
                seen_ids.add(object_id)
                posts.append(
                    SocialPost(
                        source="hackernews",
                        community="Show HN" if tag == "show_hn" else "Hacker News",
                        title=title,
                        body=str(hit.get("story_text") or "")[:2000],
                        url=hit.get("url"),
                        permalink=f"https://news.ycombinator.com/item?id={object_id}",
                        score=int(hit.get("points") or 0),
                        comment_count=int(hit.get("num_comments") or 0),
                        created_at=datetime.fromtimestamp(int(created_at_i), tz=timezone.utc),
                    )
                )

    LOGGER.info("Collected %s Hacker News posts", len(posts))
    return posts


def fetch_reddit_posts(
    subreddits: Sequence[str] = DEFAULT_SUBREDDITS,
    *,
    days: int = DEFAULT_LOOKBACK_DAYS,
    timeframe: str = DEFAULT_REDDIT_TIMEFRAME,
    limit: int = DEFAULT_REDDIT_LIMIT,
    listings: Sequence[str] = DEFAULT_REDDIT_LISTINGS,
    session: requests.Session | None = None,
    now: datetime | None = None,
) -> list[SocialPost]:
    cutoff = _cutoff(days, now=now)
    posts: list[SocialPost] = []
    seen_keys: set[str] = set()

    for subreddit in subreddits:
        for listing in listings:
            params: dict[str, Any] = {"limit": limit, "raw_json": 1}
            if listing == "top":
                params["t"] = timeframe

            response = _request(
                REDDIT_LISTING_URL_TEMPLATE.format(subreddit=subreddit, listing=listing),
                session=session,
                params=params,
            )
            if response is None:
                continue

            children = response.json().get("data", {}).get("children", [])
            for child in children:
                data = child.get("data", {})
                title = str(data.get("title") or "").strip()
                created_utc = data.get("created_utc")
                if not title or created_utc is None or data.get("stickied"):
                    continue

                created_at = datetime.fromtimestamp(float(created_utc), tz=timezone.utc)
                if created_at < cutoff:
                    continue

                permalink = str(data.get("permalink") or "")
                external_url = str(data.get("url") or "")
                # The same post can appear in both the "top" and "new" listings.
                key = str(data.get("id") or permalink or title)
                if key in seen_keys:
                    continue
                seen_keys.add(key)

                posts.append(
                    SocialPost(
                        source="reddit",
                        community=f"r/{data.get('subreddit') or subreddit}",
                        title=title,
                        body=str(data.get("selftext") or "")[:2000],
                        url=external_url if external_url and not data.get("is_self") else None,
                        permalink=f"https://www.reddit.com{permalink}" if permalink else external_url,
                        score=int(data.get("score") or 0),
                        comment_count=int(data.get("num_comments") or 0),
                        created_at=created_at,
                    )
                )

    LOGGER.info("Collected %s Reddit posts", len(posts))
    return posts


def _parse_ptt_push(raw: str | None) -> int:
    if not raw:
        return 0
    value = raw.strip()
    if value == "爆":
        return 100
    if value.startswith("X"):
        return 0
    return int(value) if value.isdigit() else 0


def _parse_ptt_date(raw: str, *, now: datetime) -> datetime | None:
    value = raw.strip()
    if "/" not in value:
        return None
    month_text, _, day_text = value.partition("/")
    try:
        month = int(month_text)
        day = int(day_text)
    except ValueError:
        return None

    year = now.year
    # PTT index pages omit the year; a month ahead of today means last year.
    if month > now.month:
        year -= 1
    try:
        return datetime(year, month, day, tzinfo=timezone.utc)
    except ValueError:
        return None


def parse_ptt_index(html: str, board: str, *, now: datetime) -> tuple[list[SocialPost], str | None]:
    """Parse one PTT board index page into posts plus the previous-page path."""
    posts: list[SocialPost] = []
    for match in PTT_ENTRY_PATTERN.finditer(html):
        href = match.group("href")
        raw_title = match.group("title")
        if not href or not raw_title:
            # Deleted posts keep the row but drop the anchor.
            continue

        title = _strip_html(raw_title)
        created_at = _parse_ptt_date(match.group("date") or "", now=now)
        if not title or created_at is None:
            continue

        posts.append(
            SocialPost(
                source="ptt",
                community=f"PTT/{board}",
                title=title,
                body="",
                url=None,
                permalink=f"{PTT_BASE_URL}{href}",
                # PTT exposes push counts, not upvotes; treat them as comments.
                score=0,
                comment_count=_parse_ptt_push(match.group("push")),
                created_at=created_at,
            )
        )

    prev_match = PTT_PREV_PAGE_PATTERN.search(html)
    return posts, prev_match.group(1) if prev_match else None


def fetch_ptt_posts(
    boards: Sequence[str] = DEFAULT_PTT_BOARDS,
    *,
    days: int = DEFAULT_LOOKBACK_DAYS,
    pages: int = DEFAULT_PTT_PAGES,
    session: requests.Session | None = None,
    now: datetime | None = None,
) -> list[SocialPost]:
    reference = now or datetime.now(timezone.utc)
    cutoff = _cutoff(days, now=reference)
    posts: list[SocialPost] = []

    for board in boards:
        next_url: str | None = PTT_BOARD_URL_TEMPLATE.format(board=board)
        for _ in range(pages):
            if next_url is None:
                break
            response = _request(next_url, session=session, cookies={"over18": "1"})
            if response is None:
                break

            page_posts, prev_path = parse_ptt_index(response.text, board, now=reference)
            posts.extend(post for post in page_posts if post.created_at >= cutoff)
            next_url = f"{PTT_BASE_URL}{prev_path}" if prev_path else None

    LOGGER.info("Collected %s PTT posts", len(posts))
    return posts


def _dedupe(posts: Iterable[SocialPost]) -> list[SocialPost]:
    seen: set[tuple[str, str]] = set()
    unique: list[SocialPost] = []
    for post in posts:
        key = (post.source, post.title.strip().lower())
        if key in seen:
            continue
        seen.add(key)
        unique.append(post)
    return unique


def collect_social_posts(
    *,
    days: int = DEFAULT_LOOKBACK_DAYS,
    session: requests.Session | None = None,
    now: datetime | None = None,
    include_hackernews: bool = True,
    include_reddit: bool = True,
    include_ptt: bool = True,
) -> tuple[list[SocialPost], dict[str, Any]]:
    """Collect posts from every enabled community source.

    Returns the community-only posts plus a stats dict describing what was
    collected and what was filtered out as news.
    """
    client = _session_or_default(session)
    raw: list[SocialPost] = []
    per_source: dict[str, int] = {}

    if include_hackernews:
        hn_posts = fetch_hackernews_posts(days=days, session=client, now=now)
        per_source["hackernews"] = len(hn_posts)
        raw.extend(hn_posts)
    if include_reddit:
        reddit_posts = fetch_reddit_posts(days=days, session=client, now=now)
        per_source["reddit"] = len(reddit_posts)
        raw.extend(reddit_posts)
    if include_ptt:
        ptt_posts = fetch_ptt_posts(days=days, session=client, now=now)
        per_source["ptt"] = len(ptt_posts)
        raw.extend(ptt_posts)

    deduped = _dedupe(raw)
    posts, news_dropped = filter_out_news(deduped)
    stats = {
        "posts_collected": len(raw),
        "posts_after_dedupe": len(deduped),
        "posts_used": len(posts),
        "news_posts_excluded": news_dropped,
        "per_source": per_source,
        "lookback_days": days,
    }
    LOGGER.info("Social collection stats: %s", stats)
    return posts, stats
