"""Advanced 5-Category USA Trending Topic Engine: credibility tiering, freshness & relevance scoring, duplicate suppression."""

from __future__ import annotations

import email.utils
import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

from src.utils import get_logger

logger = get_logger("trending_rss")

CATEGORY_FEEDS: dict[str, list[str]] = {
    "retail_pricing_trap": [
        "https://news.google.com/rss/search?q=(shrinkflation+OR+grocery+prices+OR+retail+pricing+OR+junk+fee)+when:7d&hl=en-US&gl=US&ceid=US:en",
    ],
    "tech_app_dark_pattern": [
        "https://news.google.com/rss/search?q=(subscription+price+hike+OR+streaming+price+OR+auto+renew+OR+FTC+dark+pattern)+when:7d&hl=en-US&gl=US&ceid=US:en",
    ],
    "travel_airline_scam": [
        "https://news.google.com/rss/search?q=(airline+fee+OR+hotel+resort+fee+OR+dynamic+pricing+travel+OR+uber+surge)+when:7d&hl=en-US&gl=US&ceid=US:en",
    ],
    "brain_psychology_hack": [
        "https://news.google.com/rss/search?q=(tipping+fatigue+OR+buy+now+pay+later+OR+consumer+spending+psychology+OR+credit+card+fee)+when:7d&hl=en-US&gl=US&ceid=US:en",
    ],
    "smart_loophole_story": [
        "https://news.google.com/rss/search?q=(consumer+refund+OR+FTC+settlement+OR+fee+waiver+OR+class+action+payout)+when:7d&hl=en-US&gl=US&ceid=US:en",
    ],
}

CREDIBLE_PUBLISHERS = {
    "reuters": 3.0,
    "associated press": 3.0,
    "ap news": 3.0,
    "cnbc": 2.8,
    "wall street journal": 2.8,
    "wsj": 2.8,
    "bloomberg": 2.8,
    "new york times": 2.6,
    "washington post": 2.5,
    "consumer reports": 3.0,
    "npr": 2.7,
    "cbs news": 2.4,
    "nbc news": 2.4,
    "abc news": 2.4,
    "forbes": 2.2,
    "business insider": 2.2,
    "the verge": 2.4,
    "ars technica": 2.4,
    "techcrunch": 2.3,
    "usa today": 2.3,
    "ftc": 3.0,
}

HIGH_INTEREST_KEYWORDS = {
    "fee", "fees", "price", "hike", "subscription", "hidden", "shrinkflation",
    "cancel", "auto-renew", "airline", "hotel", "resort", "streaming", "refund",
    "ftc", "tip", "tipping", "surcharge", "junk", "billing", "overcharge", "charge",
}


def parse_rss_items(xml_bytes: bytes, limit: int = 12) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    root = ET.fromstring(xml_bytes)
    for item in root.findall(".//item"):
        title_el = item.find("title")
        link_el = item.find("link")
        pub_el = item.find("pubDate")
        source_el = item.find("source")

        if title_el is None or not title_el.text:
            continue
        raw_title = html.unescape(title_el.text).strip()
        publisher = ""
        if source_el is not None and source_el.text:
            publisher = html.unescape(source_el.text).strip()
        elif " - " in raw_title:
            publisher = raw_title.rsplit(" - ", 1)[-1].strip()

        clean_title = re.sub(r"\s+-\s+[^-]+$", "", raw_title).strip()
        if len(clean_title) < 18:
            continue

        link = (link_el.text or "").strip() if link_el is not None else ""
        pub_dt = None
        if pub_el is not None and pub_el.text:
            try:
                pub_dt = email.utils.parsedate_to_datetime(pub_el.text.strip())
                if pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)
            except Exception:
                pub_dt = None

        items.append(
            {
                "title": clean_title,
                "publisher": publisher or "USA News",
                "url": link,
                "published_at": pub_dt.isoformat() if pub_dt else "",
                "pub_dt": pub_dt,
            }
        )
        if len(items) >= limit:
            break
    return items


def score_topic_item(item: dict[str, Any], now_utc: datetime | None = None) -> float:
    """Compute composite relevance + credibility + freshness score."""
    now = now_utc or datetime.now(timezone.utc)
    title_l = item["title"].lower()
    pub_l = item.get("publisher", "").lower()

    # 1. Credibility score
    cred = 1.0
    for name, weight in CREDIBLE_PUBLISHERS.items():
        if name in pub_l:
            cred = weight
            break

    # 2. Keyword & dollar-figure relevance score
    words = set(re.findall(r"[a-z\-]{3,}", title_l))
    kw_hits = len(words & HIGH_INTEREST_KEYWORDS)
    has_number = 1.5 if re.search(r"(\$\d+|\d+%)", title_l) else 0.0

    # 3. Freshness score (0..3 based on age in days)
    freshness = 1.0
    pub_dt = item.get("pub_dt")
    if isinstance(pub_dt, datetime):
        age_hours = max(0.0, (now - pub_dt).total_seconds() / 3600.0)
        if age_hours <= 24:
            freshness = 3.0
        elif age_hours <= 72:
            freshness = 2.2
        elif age_hours <= 168:
            freshness = 1.4
        else:
            freshness = 0.5

    return round(cred * 1.5 + kw_hits * 1.2 + has_number + freshness, 2)


def is_duplicate_topic(title: str, used_topics: list[str]) -> bool:
    """Prevent repeating recently covered stories based on significant keyword overlap."""
    used_lower = " ".join(used_topics[-80:]).lower()
    stop = {"price", "prices", "hidden", "consumer", "money", "company", "companies", "people", "after", "about", "their", "with", "from", "that", "this", "have", "will", "more", "what", "your"}
    words = [w for w in re.findall(r"[a-z]{4,}", title.lower()) if w not in stop]
    if not words:
        return False
    overlap = sum(1 for w in words if w in used_lower)
    return overlap >= 3


def fetch_trending_items(
    used_topics: list[str],
    category: str | None = None,
    max_items: int = 6,
) -> list[dict[str, Any]]:
    """Fetch, deduplicate, and rank fresh USA consumer headlines for the target category."""
    feed_urls: list[str] = []
    if category and category in CATEGORY_FEEDS:
        feed_urls.extend(CATEGORY_FEEDS[category])
    for cat, urls in CATEGORY_FEEDS.items():
        if cat != category:
            feed_urls.extend(urls)

    candidates: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    now_utc = datetime.now(timezone.utc)

    for idx, url in enumerate(feed_urls[:3]):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; daily-shorts-bot/2.0)"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_bytes = resp.read()
            for item in parse_rss_items(xml_bytes, limit=10):
                key = item["title"].lower()
                if key in seen_titles or is_duplicate_topic(item["title"], used_topics):
                    continue
                seen_titles.add(key)
                score = score_topic_item(item, now_utc=now_utc)
                # Bonus for exact category feed match
                if category and idx == 0:
                    score = round(score + 2.0, 2)
                item["score"] = score
                item.pop("pub_dt", None)
                candidates.append(item)
        except Exception as exc:
            logger.warning("RSS feed skipped (%s): %s", url[:60], exc)

    candidates.sort(key=lambda x: x["score"], reverse=True)
    return candidates[:max_items]


def fetch_trending_headlines(
    used_topics: list[str],
    max_items: int = 6,
    category: str | None = None,
) -> str:
    """Return a formatted, source-cited block of top-ranked USA headlines for script generation."""
    items = fetch_trending_items(used_topics=used_topics, category=category, max_items=max_items)
    if not items:
        return ""

    lines = [
        "TOP-SCORED FRESH USA NEWS HEADLINES THIS WEEK (prioritize turning ONE verified story into today's Short if it fits a clear consumer money/pricing/tech trap; do NOT fabricate allegations or numbers not supported by the source):"
    ]
    for it in items:
        src_part = f" [{it['publisher']}]" if it.get("publisher") else ""
        url_part = f" ({it['url']})" if it.get("url") else ""
        lines.append(f"  * (score={it['score']}) {it['title']}{src_part}{url_part}")
    return "\n".join(lines)
