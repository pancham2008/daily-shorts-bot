"""Self-learning YouTube Shorts analytics: Views/Likes/Comments, Hook-Style A/B Testing, and Viral Part-2 Detection."""

import json
import os
import random
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any



HOOK_STYLES = {
    "dollar_shock": "Open with a shocking exact US dollar figure the viewer just overpaid (e.g., 'You just paid $14 for a $2 item...').",
    "brand_expose": "Open by calling out an everyday retail/airline/app corporate trick (e.g., 'Airlines hide this $45 fee on screen 3...').",
    "urgent_warning": "Open with an urgent stop-doing-this warning (e.g., 'Never click Accept on a free trial before checking this...').",
    "paradox_question": "Open with a counterintuitive curiosity question (e.g., 'Why does the medium popcorn cost almost as much as large?').",
    "secret_rule": "Open with an insider rule companies hate (e.g., 'Pricing teams pray you never notice this 3-second checkout trick...').",
}


def load_history(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("videos", []))


def save_history(path: Path, videos: list[dict[str, Any]]) -> None:
    path.write_text(json.dumps({"videos": videos}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _fetch_stats_via_api(video_ids: list[str]) -> dict[str, dict[str, int]]:
    stats: dict[str, dict[str, int]] = {}
    if not video_ids:
        return stats
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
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
            resp = yt.videos().list(part="statistics", id=",".join(video_ids[i : i + 50])).execute()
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
    url = f"https://www.youtube.com/watch?v={video_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        v_m = re.search(r'"viewCount":"(\d+)"', html)
        l_m = re.search(r'"likeCount":(\d+)', html)
        c_m = re.search(r'"commentCount":\{"simpleText":"([\d,]+)"', html)
        return {
            "views": int(v_m.group(1)) if v_m else 0,
            "likes": int(l_m.group(1)) if l_m else 0,
            "comments": int(c_m.group(1).replace(",", "")) if c_m else 0,
        }
    except Exception:
        return {"views": 0, "likes": 0, "comments": 0}


def select_next_hook_and_part2(videos: list[dict[str, Any]]) -> tuple[str, dict[str, Any] | None, dict[str, float]]:
    """70% exploit best-performing hook style, 30% explore under-tested styles; detect >=2x avg viral Part-2 candidates."""
    style_scores: dict[str, list[int]] = {k: [] for k in HOOK_STYLES}
    for v in videos:
        hs = v.get("hook_style")
        if hs in style_scores:
            style_scores[hs].append(int(v.get("score", 0)))

    avg_by_style = {k: (sum(vals) / len(vals) if vals else 0.0) for k, vals in style_scores.items()}
    untested = [k for k, vals in style_scores.items() if not vals]

    if untested:
        chosen_hook = untested[0]
    elif random.random() < 0.70 and any(avg_by_style.values()):
        chosen_hook = max(avg_by_style, key=lambda k: avg_by_style[k])
    else:
        chosen_hook = random.choice(list(HOOK_STYLES.keys()))

    # Viral Part-2 Detector: find any video >= 2x channel average views (with >= 500 views) without a Part 2 yet
    part2_target = None
    view_counts = [int(v.get("views", 0)) for v in videos if int(v.get("views", 0)) > 0]
    if len(view_counts) >= 3:
        avg_views = sum(view_counts) / float(len(view_counts))
        candidates = [
            v
            for v in videos
            if int(v.get("views", 0)) >= max(500, avg_views * 2.0) and not v.get("part2_created", False)
        ]
        if candidates:
            part2_target = max(candidates, key=lambda x: int(x.get("views", 0)))

    return chosen_hook, part2_target, avg_by_style


def analyze_channel_performance(history_path: Path, report_path: Path, skip_network: bool = False) -> dict[str, Any]:
    """Refresh stats, compute Hook A/B winner & Viral Part-2 target, save report, and return strategy bundle."""
    videos = load_history(history_path)
    now_iso = datetime.now(timezone.utc).isoformat()

    if videos and not skip_network:
        ids = [v["video_id"] for v in videos if v.get("video_id")]
        api_stats = _fetch_stats_via_api(ids)
        for v in videos:
            vid = v.get("video_id", "")
            if not vid:
                continue
            st = api_stats.get(vid) or _fetch_public_views_fallback(vid)
            v["views"] = st["views"]
            v["likes"] = st["likes"]
            v["comments"] = st["comments"]
            v["score"] = st["views"] + st["likes"] * 15 + st["comments"] * 30
            v["last_checked"] = now_iso
        save_history(history_path, videos)

    chosen_hook, part2_target, avg_by_style = select_next_hook_and_part2(videos)
    ranked = sorted(videos, key=lambda x: x.get("score", 0), reverse=True)
    top_3 = ranked[:3]
    bottom_2 = ranked[-2:] if len(ranked) >= 4 else []

    best_hook = max(avg_by_style, key=lambda k: avg_by_style[k]) if any(avg_by_style.values()) else chosen_hook
    totals = {
        "total_videos": len(videos),
        "total_views": sum(int(v.get("views", 0)) for v in videos),
        "total_likes": sum(int(v.get("likes", 0)) for v in videos),
        "total_comments": sum(int(v.get("comments", 0)) for v in videos),
    }

    report = {
        "updated_at": now_iso,
        **totals,
        "best_hook_style": best_hook,
        "today_hook_style": chosen_hook,
        "hook_avg_scores": {k: round(val, 1) for k, val in avg_by_style.items()},
        "viral_part2_target": part2_target.get("topic") if part2_target else None,
        "top_performing": [
            {"topic": v["topic"], "title": v["title"], "views": v.get("views", 0), "likes": v.get("likes", 0), "comments": v.get("comments", 0)}
            for v in top_3
        ],
        "underperforming": [
            {"topic": v["topic"], "views": v.get("views", 0), "likes": v.get("likes", 0)} for v in bottom_2
        ],
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        f"TODAY'S REQUIRED HOOK STYLE ({chosen_hook}): {HOOK_STYLES[chosen_hook]}",
    ]
    if part2_target:
        lines.append(
            f"VIRAL PART-2 MODE ACTIVATED! Our past Short '{part2_target['topic']}' ('{part2_target['title']}') went viral with {part2_target.get('views', 0)} views. Create a fresh PART 2 / closely related deep-dive follow-up on a sister trap in the exact same category!"
        )
    if any(v.get("views", 0) > 0 for v in top_3):
        lines.append("TOP WINNING TOPICS (double down on this energy):")
        for v in top_3:
            lines.append(f"  + {v['topic']} ({v.get('views', 0)} views, {v.get('likes', 0)} likes, {v.get('comments', 0)} comments)")
    if bottom_2 and any(v.get("views", 0) > 0 for v in top_3):
        lines.append("WEAKER TOPICS (avoid similar slow angles):")
        for v in bottom_2:
            lines.append(f"  - {v['topic']} ({v.get('views', 0)} views)")

    return {
        "feedback_text": "\n".join(lines),
        "chosen_hook": chosen_hook,
        "best_hook": best_hook,
        "part2_target": part2_target,
        "totals": totals,
    }
