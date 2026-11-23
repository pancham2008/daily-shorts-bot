"""Pro V10 Cinema 3D Forever AI Channel Manager: Auto Comment Replies + Self-Critique + Remotion 3D + Unlisted (12m) -> Public."""

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from src.analyze_performance import analyze_channel_performance, load_history, save_history
from src.fetch_trending import fetch_trending_headlines
from src.generate_script import generate_short_script, load_used_topics, save_used_topic
from src.generate_voice import generate_voiceover
from src.notify_telegram import send_telegram_report
from src.render_video import render_short_video
from src.reply_comments import auto_reply_recent_comments
from src.upload_youtube import upload_short


def main() -> None:
    parser = argparse.ArgumentParser(description="Pro V10 Cinema 3D YouTube Shorts AI Manager")
    parser.add_argument("--dry-run", action="store_true", help="Generate video locally without uploading to YouTube")
    parser.add_argument("--config", default="config.json", help="Path to config.json")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    config = json.loads((root / args.config).read_text(encoding="utf-8"))
    used_topics_path = root / "used_topics.json"
    history_path = root / "video_history.json"
    report_path = root / "performance_report.json"
    strategy_path = root / "strategy_memory.json"
    replied_path = root / "replied_comments.json"
    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset_name = config.get("preset", "money_traps")
    preset = config["presets"][preset_name]
    video_cfg = config["video"]

    past_videos = load_history(history_path)
    print("[1/8] Checking & auto-replying to viewer comments/questions on recent Shorts...")
    viewer_questions = auto_reply_recent_comments(past_videos, replied_path, max_replies_per_run=8)

    print("[2/8] Analyzing past Shorts & running Daily AI Self-Critique (forever loop)...")
    strategy = analyze_channel_performance(
        history_path=history_path,
        report_path=report_path,
        strategy_path=strategy_path,
        viewer_questions=viewer_questions,
    )
    chosen_type = strategy["chosen_type"]
    chosen_hook = strategy["chosen_hook"]
    part2_target = strategy["part2_target"]
    print(f"      Selected Type: {chosen_type} | Hook: {chosen_hook} | Part-2: {part2_target['topic'] if part2_target else 'None'}")

    used_topics = load_used_topics(used_topics_path)
    print("[3/8] Fetching fresh trending USA consumer/pricing/tech RSS headlines...")
    trending_context = "" if part2_target else fetch_trending_headlines(used_topics=used_topics, max_items=6)

    print(f"[4/8] Generating V10 Cinema 3D {chosen_type} script...")
    meta = generate_short_script(
        config=config,
        used_topics=used_topics,
        analytics_feedback=strategy["feedback_text"],
        trending_context=trending_context,
    )
    print(f"      Topic: {meta['topic']}")
    print(f"      Title: {meta['title']}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    mp3_path = out_dir / f"voice_{stamp}.mp3"
    captions_path = out_dir / f"captions_{stamp}.json"
    video_path = out_dir / f"short_{stamp}.mp4"

    print("[5/8] Generating neural voiceover & sentence-clean karaoke captions via edge-tts...")
    captions = generate_voiceover(
        script_text=meta["script"],
        mp3_path=mp3_path,
        captions_json_path=captions_path,
        voice=config.get("voice", "en-US-AndrewMultilingualNeural"),
        rate=config.get("voice_rate", "+7%"),
        pitch=config.get("voice_pitch", "+0Hz"),
        max_words_per_caption=video_cfg.get("max_words_per_caption", 3),
    )

    print("[6/8] Rendering 1080x1920 V10 Cinema 3D Short + Twist BGM Drop + Per-Scene SFX...")
    render_short_video(
        audio_path=mp3_path,
        captions=captions,
        output_mp4=video_path,
        badge_text=preset["badge"],
        hook_headline=meta["hook_headline"],
        brand_tag=video_cfg.get("brand_tag", "@PanchamDocs"),
        scenes=meta.get("scenes", []),
        bgm_volume=video_cfg.get("bgm_volume", 0.16),
    )

    if args.dry_run:
        print("[7/8] Dry-run enabled — skipping YouTube upload.")
        return

    wait_mins = int(os.environ.get("UNLISTED_WAIT_MINUTES", str(config.get("unlisted_wait_minutes", 12))))
    print(f"[7/8] Uploading Short as UNLISTED first ({wait_mins} min hold), then auto-publishing PUBLIC...")
    merged_tags = list(dict.fromkeys(meta.get("tags", []) + preset.get("default_tags", [])))[:15]
    result = upload_short(
        video_path=video_path,
        title=meta["title"],
        description=meta["description"],
        tags=merged_tags,
        privacy_status=config.get("privacy_status", "public"),
        category_id=config.get("category_id", "27"),
        made_for_kids=config.get("made_for_kids", False),
        unlisted_wait_minutes=wait_mins,
    )
    save_used_topic(used_topics_path, meta["topic"])

    history = load_history(history_path)
    if part2_target:
        for item in history:
            if item.get("video_id") == part2_target.get("video_id"):
                item["part2_created"] = True
    history.append(
        {
            "video_id": result.get("video_id", ""),
            "url": result.get("url", ""),
            "topic": meta["topic"],
            "title": meta["title"],
            "video_type": chosen_type,
            "hook_style": chosen_hook,
            "is_part2": bool(part2_target),
            "part2_created": False,
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
            "views": 0,
            "likes": 0,
            "comments": 0,
            "score": 0,
        }
    )
    save_history(history_path, history)

    print("[8/8] Sending daily morning Telegram report...")
    send_telegram_report(
        title=meta["title"],
        topic=f"[{chosen_type}] {meta['topic']}",
        url=result.get("url", ""),
        hook_style=chosen_hook,
        is_part2=bool(part2_target),
        best_hook=f"{strategy['best_type']} / {strategy['best_hook']}",
        totals=strategy["totals"],
    )
    print(f"      Done! Live URL: {result['url']} (privacy={result['privacy_status']})")


if __name__ == "__main__":
    main()
