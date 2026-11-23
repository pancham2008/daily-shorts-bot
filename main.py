"""PanchamDocs daily-shorts-bot v2: Autonomous ₹0 AI YouTube Shorts Factory (Remotion 3D + Unlisted 12m -> Public)."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.analyze_performance import analyze_channel_performance, load_history, save_history
from src.fetch_trending import fetch_trending_headlines
from src.generate_script import generate_short_script, load_used_topics, save_used_topic
from src.generate_voice import generate_voiceover
from src.notify_telegram import send_failure_alert, send_telegram_report
from src.render_video import render_short_video
from src.reply_comments import auto_reply_recent_comments
from src.upload_youtube import upload_short
from src.utils import atomic_write_json, cleanup_temp_outputs, get_logger, safe_read_json

logger = get_logger("main")


def main() -> None:
    parser = argparse.ArgumentParser(description="PanchamDocs Autonomous AI YouTube Shorts Factory (v2)")
    parser.add_argument("--dry-run", action="store_true", help="Generate video locally without uploading to YouTube")
    parser.add_argument("--config", default="config.json", help="Path to config.json")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    config = safe_read_json(root / args.config, {})
    if not config or "presets" not in config:
        raise RuntimeError(f"Invalid or missing configuration file: {args.config}")

    used_topics_path = root / "used_topics.json"
    history_path = root / "video_history.json"
    report_path = root / "performance_report.json"
    strategy_path = root / "strategy_memory.json"
    replied_path = root / "replied_comments.json"
    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset_name = config.get("preset", "money_traps")
    preset = config["presets"][preset_name]
    video_cfg = config.get("video", {})
    mod_cfg = config.get("comment_moderation", {})

    stage = "init"
    try:
        stage = "comments"
        past_videos = load_history(history_path)
        logger.info("[1/8] Checking & moderating viewer comments on recent Shorts...")
        viewer_questions = auto_reply_recent_comments(
            past_videos,
            replied_path,
            max_replies_per_run=int(mod_cfg.get("max_replies_per_run", 8)),
            enabled=bool(mod_cfg.get("enabled", True)),
        )

        stage = "analytics"
        logger.info("[2/8] Analyzing past Shorts & running Self-Critique loop...")
        strategy = analyze_channel_performance(
            history_path=history_path,
            report_path=report_path,
            strategy_path=strategy_path,
            viewer_questions=viewer_questions,
        )
        chosen_type = strategy["chosen_type"]
        chosen_hook = strategy["chosen_hook"]
        part2_target = strategy["part2_target"]
        logger.info(
            "Selected Type=%s | Hook=%s | Part-2=%s",
            chosen_type,
            chosen_hook,
            part2_target["topic"] if part2_target else "None",
        )

        stage = "trending_rss"
        used_topics = load_used_topics(used_topics_path)
        logger.info("[3/8] Scoring fresh USA consumer/pricing/tech RSS headlines...")
        trending_context = (
            ""
            if part2_target
            else fetch_trending_headlines(used_topics=used_topics, max_items=6, category=chosen_type)
        )

        stage = "script_generation"
        logger.info("[4/8] Generating source-grounded 3D storyboard script (%s)...", chosen_type)
        meta = generate_short_script(
            config=config,
            used_topics=used_topics,
            analytics_feedback=strategy["feedback_text"],
            trending_context=trending_context,
        )
        logger.info("Topic: %s | Title: %s", meta["topic"], meta["title"])

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        mp3_path = out_dir / f"voice_{stamp}.mp3"
        captions_path = out_dir / f"captions_{stamp}.json"
        storyboard_path = out_dir / f"storyboard_{stamp}.json"
        video_path = out_dir / f"short_{stamp}.mp4"
        atomic_write_json(storyboard_path, meta, create_backup=False)

        stage = "voiceover"
        logger.info("[5/8] Generating neural voiceover & sentence-clean karaoke captions...")
        captions = generate_voiceover(
            script_text=meta["script"],
            mp3_path=mp3_path,
            captions_json_path=captions_path,
            voice=config.get("voice", "en-US-AndrewMultilingualNeural"),
            rate=config.get("voice_rate", "+6%"),
            pitch=config.get("voice_pitch", "+0Hz"),
            max_words_per_caption=int(video_cfg.get("max_words_per_caption", 3)),
        )

        stage = "render_3d"
        logger.info("[6/8] Rendering 1080x1920 Remotion + Three.js 3D Short (--gl=swangle)...")
        render_short_video(
            audio_path=mp3_path,
            captions=captions,
            output_mp4=video_path,
            badge_text=preset["badge"],
            hook_headline=meta["hook_headline"],
            brand_tag=video_cfg.get("brand_tag", "@PanchamDocs"),
            scenes=meta.get("scenes", []),
            bgm_volume=float(video_cfg.get("bgm_volume", 0.16)),
            gl_renderer=str(video_cfg.get("gl_renderer", "swangle")),
        )

        if args.dry_run:
            logger.info("[7/8] Dry-run enabled — skipping YouTube upload. Output: %s", video_path.name)
            cleanup_temp_outputs(out_dir, keep_latest=2)
            return

        stage = "youtube_upload"
        wait_mins = int(os.environ.get("UNLISTED_WAIT_MINUTES", str(config.get("unlisted_wait_minutes", 12))))
        logger.info("[7/8] Uploading UNLISTED (%d min hold + processing check) -> PUBLIC...", wait_mins)
        merged_tags = list(dict.fromkeys(meta.get("tags", []) + preset.get("default_tags", [])))[:15]
        history = load_history(history_path)
        result = upload_short(
            video_path=video_path,
            title=meta["title"],
            description=meta["description"],
            tags=merged_tags,
            privacy_status=config.get("privacy_status", "public"),
            category_id=config.get("category_id", "27"),
            made_for_kids=bool(config.get("made_for_kids", False)),
            unlisted_wait_minutes=wait_mins,
            history=history,
            topic=meta["topic"],
        )
        save_used_topic(used_topics_path, meta["topic"])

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
                "sources": meta.get("sources", []),
                "video_type": chosen_type,
                "hook_style": chosen_hook,
                "is_part2": bool(part2_target),
                "part2_created": False,
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "privacy_status": result.get("privacy_status", "public"),
                "processing_status": result.get("processing_status", ""),
                "metrics_status": "pending",
                "views": None,
                "likes": None,
                "comments": None,
                "score": 0,
            }
        )
        save_history(history_path, history)

        stage = "telegram_report"
        logger.info("[8/8] Sending optional Telegram digest...")
        send_telegram_report(
            title=meta["title"],
            topic=f"[{chosen_type}] {meta['topic']}",
            url=result.get("url", ""),
            hook_style=chosen_hook,
            is_part2=bool(part2_target),
            best_hook=f"{strategy['best_type']} / {strategy['best_hook']}",
            totals=strategy["totals"],
            privacy_status=result.get("privacy_status", "public"),
        )
        removed = cleanup_temp_outputs(out_dir, keep_latest=2)
        logger.info("Done! URL=%s (privacy=%s, cleaned=%d temp files)", result["url"], result["privacy_status"], removed)
    except Exception as exc:
        logger.error("Pipeline failed at stage '%s': %s", stage, exc)
        send_failure_alert(stage, str(exc))
        sys.exit(1)


if __name__ == "__main__":
    main()
