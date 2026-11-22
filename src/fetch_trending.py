"""Fetch fresh trending USA consumer/pricing/fee/tech news headlines via free public RSS feeds."""

import html
import re
import urllib.request
import xml.etree.ElementTree as ET

RSS_FEEDS = [
    "https://news.google.com/rss/search?q=(hidden+fee+OR+price+hike+OR+subscription+price+OR+shrinkflation+OR+junk+fee)+when:7d&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=(airline+fee+OR+hotel+fee+OR+streaming+price+OR+consumer+scam)+when:7d&hl=en-US&gl=US&ceid=US:en",
]


def parse_rss_titles(xml_bytes: bytes, limit: int = 8) -> list[str]:
    titles: list[str] = []
    root = ET.fromstring(xml_bytes)
    for item in root.findall(".//item"):
        title_el = item.find("title")
        if title_el is None or not title_el.text:
            continue
        raw = html.unescape(title_el.text).strip()
        # Strip trailing " - Publisher Name"
        clean = re.sub(r"\s+-\s+[^-]+$", "", raw).strip()
        if clean and len(clean) >= 20:
            titles.append(clean)
        if len(titles) >= limit:
            break
    return titles


def fetch_trending_headlines(used_topics: list[str], max_items: int = 6) -> str:
    """Return a formatted block of fresh USA trending consumer headlines, or empty string on failure."""
    used_lower = " ".join(used_topics[-60:]).lower()
    collected: list[str] = []
    seen: set[str] = set()

    for url in RSS_FEEDS:
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; daily-shorts-bot/5.1)"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_bytes = resp.read()
            for title in parse_rss_titles(xml_bytes, limit=8):
                key = title.lower()
                if key in seen:
                    continue
                # Skip if major keywords already covered recently
                words = [w for w in re.findall(r"[a-z]{5,}", key) if w not in ("price", "prices", "hidden", "consumer", "money")]
                if words and sum(1 for w in words if w in used_lower) >= 3:
                    continue
                seen.add(key)
                collected.append(title)
                if len(collected) >= max_items:
                    break
        except Exception as exc:
            print(f"      [Trending RSS] Feed skipped ({exc})")
        if len(collected) >= max_items:
            break

    if not collected:
        return ""

    lines = [
        "FRESH TRENDING USA NEWS HEADLINES THIS WEEK (prioritize turning ONE of these real trending stories into today's Short if it fits a clear consumer money/pricing/tech trap; otherwise pick a killer evergreen trap):"
    ]
    for h in collected:
        lines.append(f"  * {h}")
    return "\n".join(lines)
