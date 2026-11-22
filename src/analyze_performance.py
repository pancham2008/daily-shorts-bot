"""Forever Continuous Self-Improving YouTube Analytics Engine: AI Daily Self-Critique + 80/20 Winner/Explore + Viral Part-2."""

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
    return list(json.loads(path.read_text(encoding="utf-8")).get("videos", []))


def save_history(path: Path, videos: list[dict[str, Any]]) -> None:
    path.write_text(json.dumps({"videos": videos}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_strategy_memory(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"iteration": 0, "do_rules": [], "avoid_rules": [], "next_experiment": "", "last_critique": ""}
    return json.loads(path.read_text(encoding="utf-8"))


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
                token=None, refresh_token=rtok, token_uri="https://oauth2.googleapis.com/token", client_id=cid, client_secret=csec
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


def _evolve_strategy_memory(
    videos: list[dict[str, Any]],
    strategy_path: Path,
    viewer_questions: list[str],
) -> dict[str, Any]:
    """Continuously diagnose what worked vs what flopped and evolve permanent Do/Avoid rules via Groq."""
    mem = load_strategy_memory(strategy_path)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if len(videos) < 2 or not api_key.startswith("gsk_"):
        return mem

    recent = videos[-10:]
    summary = "\n".join(
        f"- [{v.get('video_type', '?')} | {v.get('hook_style', '?')}] '{v.get('title', '')}' -> {v.get('views', 0)} views, {v.get('likes', 0)} likes, {v.get('comments', 0)} comments"
        for v in recent
    )
    q_block = "\n".join(f"- {q}" for q in viewer_questions[:5]) if viewer_questions else "None yet."

    prompt = f"""You are a ruthless YouTube Shorts growth analyst continuously improving this channel forever.
Review the last {len(recent)} published Shorts and audience questions:
{summary}

Recent viewer questions in comments:
{q_block}

Previous strategy rules:
{json.dumps(mem, ensure_ascii=False)}

Diagnose WHY the lowest-view videos underperformed and WHY the highest-view videos won.
Return strictly valid JSON with keys:
- "do_rules": list of 3 concrete, actionable rules to maximize views & retention today
- "avoid_rules": list of 2 concrete mistakes/patterns to avoid based on weak videos
- "next_experiment": 1 bold creative experiment to beat our current record views
- "last_critique": 1-sentence honest diagnosis of our latest video's performance
"""
    payload = json.dumps(
        {
            "model": "openai/gpt-oss-20b",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.6,
            "max_tokens": 600,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=payload,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "daily-shorts-bot/8.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
            s, e = raw.find("{"), raw.rfind("}")
            updated = json.loads(raw[s : e + 1])
            mem["iteration"] = int(mem.get("iteration", 0)) + 1
            mem["do_rules"] = updated.get("do_rules", mem.get("do_rules", []))[:4]
            mem["avoid_rules"] = updated.get("avoid_rules", mem.get("avoid_rules", []))[:3]
            mem["next_experiment"] = str(updated.get("next_experiment", mem.get("next_experiment", "")))[:200]
            mem["last_critique"] = str(updated.get("last_critique", ""))[:220]
            strategy_path.write_text(json.dumps(mem, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"      [Self-Critique #{mem['iteration']}] {mem['last_critique']}")
    except Exception as exc:
        print(f"      [Self-Critique] Skipped ({exc})")
    return mem


def _pick_winner_bandit(keys: list[str], scores_map: dict[str, list[int]], exploit_prob: float = 0.80) -> tuple[str, dict[str, float]]:
    avgs = {k: (sum(scores_map[k]) / len(scores_map[k]) if scores_map[k] else 0.0) for k in keys}
    untested = [k for k in keys if not scores_map[k]]
    if untested:
        return untested[0], avgs
    best = max(keys, key=lambda k: avgs[k])
    if random.random() < exploit_prob and avgs[best] > 0:
        return best, avgs
    others = [k for k in keys if k != best] or keys
    return random.choice(others), avgs


def analyze_channel_performance(
    history_path: Path,
    report_path: Path,
    strategy_path: Path | None = None,
    viewer_questions: list[str] | None = None,
    skip_network: bool = False,
) -> dict[str, Any]:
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

    # Continuous Forever AI Self-Critique
    mem = {}
    if strategy_path:
        mem = _evolve_strategy_memory(videos, strategy_path, viewer_questions or []) if not skip_network else load_strategy_memory(strategy_path)

    type_scores: dict[str, list[int]] = {k: [] for k in VIDEO_TYPES}
    hook_scores: dict[str, list[int]] = {k: [] for k in HOOK_STYLES}
    for v in videos:
        vt, hs = v.get("video_type"), v.get("hook_style")
        if vt in type_scores:
            type_scores[vt].append(int(v.get("score", 0)))
        if hs in hook_scores:
            hook_scores[hs].append(int(v.get("score", 0)))

    chosen_type, type_avgs = _pick_winner_bandit(list(VIDEO_TYPES.keys()), type_scores, exploit_prob=0.80)
    chosen_hook, hook_avgs = _pick_winner_bandit(list(HOOK_STYLES.keys()), hook_scores, exploit_prob=0.80)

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
        "best_hook_style": best_hook,
        "today_hook_style": chosen_hook,
        "latest_ai_critique": mem.get("last_critique", ""),
        "next_experiment": mem.get("next_experiment", ""),
        "top_performing": [
            {"topic": v["topic"], "video_type": v.get("video_type", ""), "views": v.get("views", 0), "likes": v.get("likes", 0), "comments": v.get("comments", 0)}
            for v in top_3
        ],
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        f"TODAY'S MANDATORY VIDEO TYPE ({chosen_type}): {VIDEO_TYPES[chosen_type]}",
        f"TODAY'S MANDATORY SHOCKING HOOK ({chosen_hook}): {HOOK_STYLES[chosen_hook]}",
    ]
    if mem.get("do_rules"):
        lines.append("EVOLVING WINNING RULES (FOLLOW THESE):")
        lines.extend(f"  + {r}" for r in mem["do_rules"])
    if mem.get("avoid_rules"):
        lines.append("MISTAKES TO AVOID FROM PAST WEAK VIDEOS:")
        lines.extend(f"  - {r}" for r in mem["avoid_rules"])
    if mem.get("next_experiment"):
        lines.append(f"TODAY'S IMPROVEMENT EXPERIMENT: {mem['next_experiment']}")
    if viewer_questions:
        lines.append("AUDIENCE QUESTIONS FROM COMMENTS (great inspiration for today's Short):")
        lines.extend(f"  ? {q}" for q in viewer_questions[:3])
    if part2_target:
        lines.append(f"VIRAL PART-2 MODE: '{part2_target['topic']}' hit {part2_target.get('views', 0)} views! Make a sister Part-2 deep dive.")

    return {
        "feedback_text": "\n".join(lines),
        "chosen_type": chosen_type,
        "best_type": best_type,
        "chosen_hook": chosen_hook,
        "best_hook": best_hook,
        "part2_target": part2_target,
        "totals": totals,
    }
