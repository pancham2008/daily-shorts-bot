"""Self-learning YouTube Shorts analytics: Multi-Type Video Rotation, Hook A/B Testing & Viral Part-2 Detector."""

import json
import os
import random
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VIDEO_TYPES = {
    "retail_pricing_trap": "Supermarket, coffee shop, mall, or retail pricing trick (decoy pricing, shrinkflation, fake 50% off tags, shelf placement).",
    "tech_app_dark_pattern": "Smartphone app, streaming service, free-trial, or online checkout dark pattern designed to silently drain money.",
    "travel_airline_scam": "Airline, hotel, Uber, or booking-site hidden fee trap (dynamic pricing, resort fees, fake 'only 2 seats left' urgency).",
    "brain_psychology_hack": "Surprising behavioral psychology / brain bias trick used by banks, casinos, or big brands to make people overspend.",
    "smart_loophole_story": "Shocking true-story legal money loophole or corporate backfire where an ordinary person outsmarted a giant company.",
}

HOOK_STYLES = {
    "shock_revelation": "Open with a jaw-dropping 'WAIT, WHAT?!' shock fact that makes viewers freeze mid-scroll.",
    "dollar_shock": "Open with a shocking exact US dollar amount the viewer is silently losing without realizing it.",
    "brand_expose": "Open by calling out a sneaky corporate trick everyone sees every week.",
    "urgent_warning": "Open with an urgent 'STOP doing this before you lose money' warning.",
    "paradox_question": "Open with a wild counterintuitive question that forces the viewer to stay for the answer.",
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


def _pick_bandit(keys: list[str], scores_map: dict[str, list[int]], last_used: str | None, exploit_prob: float = 0.65) -> tuple[str, dict[str, float]]:
    avgs = {k: (sum(scores_map[k]) / len(scores_map[k]) if scores_map[k] else 0.0) for k in keys}
    # Never repeat yesterday's exact type so every day feels fresh!
    allowed = [k for k in keys if k != last_used] or keys
    untested = [k for k in allowed if not scores_map[k]]
    if untested:
        return untested[0], avgs
    if random.random() < exploit_prob and any(avgs[k] > 0 for k in allowed):
        return max(allowed, key=lambda k: avgs[k]), avgs
    return random.choice(allowed), avgs


def analyze_channel_performance(history_path: Path, report_path: Path, skip_network: bool = False) -> dict[str, Any]:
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

    type_scores: dict[str, list[int]] = {k: [] for k in VIDEO_TYPES}
    hook_scores: dict[str, list[int]] = {k: [] for k in HOOK_STYLES}
    for v in videos:
        vt = v.get("video_type")
        hs = v.get("hook_style")
        if vt in type_scores:
            type_scores[vt].append(int(v.get("score", 0)))
        if hs in hook_scores:
            hook_scores[hs].append(int(v.get("score", 0)))

    last_type = videos[-1].get("video_type") if videos else None
    last_hook = videos[-1].get("hook_style") if videos else None
    chosen_type, type_avgs = _pick_bandit(list(VIDEO_TYPES.keys()), type_scores, last_type, exploit_prob=0.65)
    chosen_hook, hook_avgs = _pick_bandit(list(HOOK_STYLES.keys()), hook_scores, last_hook, exploit_prob=0.70)

    # Viral Part-2 Detector
    part2_target = None
    view_counts = [int(v.get("views", 0)) for v in videos if int(v.get("views", 0)) > 0]
    if len(view_counts) >= 3:
        avg_views = sum(view_counts) / float(len(view_counts))
        cands = [v for v in videos if int(v.get("views", 0)) >= max(500, avg_views * 2.0) and not v.get("part2_created", False)]
        if cands:
            part2_target = max(cands, key=lambda x: int(x.get("views", 0)))

    best_type = max(type_avgs, key=lambda k: type_avgs[k]) if any(type_avgs.values()) else chosen_type
    best_hook = max(hook_avgs, key=lambda k: hook_avgs[k]) if any(hook_avgs.values()) else chosen_hook

    ranked = sorted(videos, key=lambda x: x.get("score", 0), reverse=True)
    top_3 = ranked[:3]
    totals = {
        "total_videos": len(videos),
        "total_views": sum(int(v.get("views", 0)) for v in videos),
        "total_likes": sum(int(v.get("likes", 0)) for v in videos),
        "total_comments": sum(int(v.get("comments", 0)) for v in videos),
    }

    report = {
        "updated_at": now_iso,
        **totals,
        "best_video_type": best_type,
        "today_video_type": chosen_type,
        "video_type_avg_scores": {k: round(val, 1) for k, val in type_avgs.items()},
        "best_hook_style": best_hook,
        "today_hook_style": chosen_hook,
        "hook_avg_scores": {k: round(val, 1) for k, val in hook_avgs.items()},
        "viral_part2_target": part2_target.get("topic") if part2_target else None,
        "top_performing": [
            {"topic": v["topic"], "video_type": v.get("video_type", ""), "views": v.get("views", 0), "likes": v.get("likes", 0), "comments": v.get("comments", 0)}
            for v in top_3
        ],
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        f"TODAY'S MANDATORY VIDEO TYPE ({chosen_type}): {VIDEO_TYPES[chosen_type]}",
        f"TODAY'S MANDATORY SHOCKING OPENING HOOK ({chosen_hook}): {HOOK_STYLES[chosen_hook]}",
    ]
    if part2_target:
        lines.append(
            f"VIRAL PART-2 MODE: Past Short '{part2_target['topic']}' hit {part2_target.get('views', 0)} views! Make a fresh sister-topic Part 2 in the same category."
        )
    if any(v.get("views", 0) > 0 for v in top_3):
        lines.append("TOP WINNING VIDEOS SO FAR (match or beat this energy):")
        for v in top_3:
            lines.append(f"  + [{v.get('video_type', 'general')}] {v['topic']} ({v.get('views', 0)} views, {v.get('likes', 0)} likes, {v.get('comments', 0)} comments)")

    return {
        "feedback_text": "\n".join(lines),
        "chosen_type": chosen_type,
        "best_type": best_type,
        "chosen_hook": chosen_hook,
        "best_hook": best_hook,
        "part2_target": part2_target,
        "totals": totals,
    }
