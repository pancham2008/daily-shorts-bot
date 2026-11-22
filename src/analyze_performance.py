"""Analyze views, likes, and comments of all published Shorts and generate optimization insights for the next Short."""

import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


def load_history(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("videos", []))


def save_history(path: Path, videos: list[dict[str, Any]]) -> None:
    path.write_text(json.dumps({"videos": videos}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _fetch_stats_via_api(video_ids: list[str]) -> dict[str, dict[str, int]]:
    """Try YouTube Data API v3 videos.list (works if OAuth includes youtube.readonly or YOUTUBE_API_KEY is set)."""
    stats: dict[str, dict[str, int]] = {}
    if not video_ids:
        return stats
    try:
        api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
        if api_key:
            yt = build("youtube", "v3", developerKey=api_key)
        else:
            cid = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
            csec = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
            rtok = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
            if not all([cid, csec, rtok]):
                return stats
            creds = Credentials(
                token=None,
                refresh_token=rtok,
                token_uri="https://oauth2.googleapis.com/token",
                client_id=cid,
                client_secret=csec,
            )
            creds.refresh(Request())
            yt = build("youtube", "v3", credentials=creds)

        for i in range(0, len(video_ids), 50):
            batch = video_ids[i : i + 50]
            resp = yt.videos().list(part="statistics", id=",".join(batch)).execute()
            for item in resp.get("items", []):
                st = item.get("statistics", {})
                stats[item["id"]] = {
                    "views": int(st.get("viewCount", 0)),
                    "likes": int(st.get("likeCount", 0)),
                    "comments": int(st.get("commentCount", 0)),
                }
    except Exception as exc:
        print(f"      [Analytics] API stats skipped ({exc}); using public stats fallback.")
    return stats


def _fetch_public_views_fallback(video_id: str) -> dict[str, int]:
    """Zero-auth public metadata fallback for public Shorts when OAuth only has youtube.upload scope."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        v_match = re.search(r'"viewCount":"(\d+)"', html)
        l_match = re.search(r'"likeCount":(\d+)', html)
        c_match = re.search(r'"commentCount":\{"simpleText":"([\d,]+)"', html)
        views = int(v_match.group(1)) if v_match else 0
        likes = int(l_match.group(1)) if l_match else 0
        comments = int(c_match.group(1).replace(",", "")) if c_match else 0
        return {"views": views, "likes": likes, "comments": comments}
    except Exception:
        return {"views": 0, "likes": 0, "comments": 0}


def analyze_channel_performance(history_path: Path, report_path: Path) -> str:
    """Refresh stats for all past published Shorts, rank winners vs weak topics, and return prompt guidance."""
    videos = load_history(history_path)
    if not videos:
        return "No published videos yet. Focus on an ultra-relatable everyday US dollar pricing trap."

    ids = [v["video_id"] for v in videos if v.get("video_id")]
    api_stats = _fetch_stats_via_api(ids)

    now_iso = datetime.now(timezone.utc).isoformat()
    for v in videos:
        vid = v.get("video_id", "")
        if not vid:
            continue
        st = api_stats.get(vid) or _fetch_public_views_fallback(vid)
        v["views"] = st["views"]
        v["likes"] = st["likes"]
        v["comments"] = st["comments"]
        # Weighted engagement score: views + likes*15 + comments*30
        v["score"] = st["views"] + st["likes"] * 15 + st["comments"] * 30
        v["last_checked"] = now_iso

    save_history(history_path, videos)

    ranked = sorted(videos, key=lambda x: x.get("score", 0), reverse=True)
    top_3 = ranked[:3]
    bottom_2 = ranked[-2:] if len(ranked) >= 4 else []

    report = {
        "updated_at": now_iso,
        "total_tracked_videos": len(videos),
        "total_views": sum(v.get("views", 0) for v in videos),
        "total_likes": sum(v.get("likes", 0) for v in videos),
        "total_comments": sum(v.get("comments", 0) for v in videos),
        "top_performing": [
            {"topic": v["topic"], "title": v["title"], "views": v.get("views", 0), "likes": v.get("likes", 0), "comments": v.get("comments", 0)}
            for v in top_3
        ],
        "underperforming": [
            {"topic": v["topic"], "title": v["title"], "views": v.get("views", 0), "likes": v.get("likes", 0), "comments": v.get("comments", 0)}
            for v in bottom_2
        ],
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = ["REAL CHANNEL PERFORMANCE DATA (use this to beat past videos):"]
    if any(v.get("views", 0) > 0 for v in top_3):
        lines.append("TOP WINNING TOPICS/HOOKS (audience loved these — double down on similar energy & angles):")
        for v in top_3:
            lines.append(
                f"  + Topic: {v['topic']} | Title: {v['title']} | Views: {v.get('views', 0)}, Likes: {v.get('likes', 0)}, Comments: {v.get('comments', 0)}"
            )
    if bottom_2 and any(v.get("views", 0) > 0 for v in top_3):
        lines.append("WEAKER TOPICS (avoid similar slow/abstract angles):")
        for v in bottom_2:
            lines.append(f"  - Topic: {v['topic']} | Views: {v.get('views', 0)}, Likes: {v.get('likes', 0)}")
    lines.append("ACTION: Make today's hook even punchier and more concrete than the top winners above.")
    return "\n".join(lines)
