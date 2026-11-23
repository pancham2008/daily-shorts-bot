"""PanchamDocs v4: Real-Footage Cinema + AI Quality Manager Approval Loop (Reject->Delete->Fix->Retry) + Unlisted(12m)->Public."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.analyze_performance import analyze_channel_performance, load_history, save_history
from src.channel_ceo_agent import run_ceo_channel_audit
from src.fetch_trending import fetch_trending_headlines
from src.generate_script import generate_short_script, load_used_topics, save_used_topic
from src.generate_voice import generate_voiceover
from src.notify_telegram import send_failure_alert, send_telegram_report
from src.quality_manager import delete_rejected_artifacts, review_rendered_short
from src.render_video import render_short_video
from src.reply_comments import auto_reply_recent_comments
from src.upload_youtube import upload_short
from src.utils import atomic_write_json, cleanup_temp_outputs, get_logger, safe_read_json

logger = get_logger("main")


def main() -> None:
    parser = argparse.ArgumentParser(description="PanchamDocs Autonomous AI YouTube Shorts Factory (v4 Manager Gate)")
    parser.add_argument("--dry-run", action="store_true", help="Generate & review video locally without uploading to YouTube")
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
    ceo_log_path = root / "ceo_decisions.json"
    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset_name = config.get("preset", "money_traps")
    preset = config["presets"][preset_name]
    video_cfg = config.get("video", {})
    mod_cfg = config.get("comment_moderation", {})
    qc_cfg = config.get("quality_manager", {})
    max_attempts = int(os.environ.get("MAX_QC_ATTEMPTS", str(qc_cfg.get("max_attempts", 3))))
    min_score = float(qc_cfg.get("min_score", 7.5))

    stage = "init"
    try:
        stage = "comments"
        past_videos = load_history(history_path)
        logger.info("[1/9] Checking & moderating viewer comments on recent Shorts...")
        viewer_questions = auto_reply_recent_comments(
            past_videos,
            replied_path,
            max_replies_per_run=int(mod_cfg.get("max_replies_per_run", 8)),
            enabled=bool(mod_cfg.get("enabled", True)),
        )

        stage = "analytics"
        logger.info("[2/9] Analyzing past Shorts & running Self-Critique loop...")
        strategy = analyze_channel_performance(
            history_path=history_path,
            report_path=report_path,
            strategy_path=strategy_path,
            viewer_questions=viewer_questions,
        )
        chosen_type = strategy["chosen_type"]
        chosen_hook = strategy["chosen_hook"]
        part2_target = strategy["part2_target"]
        stage = "ceo_audit"
        logger.info("[2b/9] AI Channel CEO Agent auditing past Shorts (Keep / Rescue / Private-or-Delete)...")
        live_hist = load_history(history_path)
        ceo_result = run_ceo_channel_audit(
            videos=live_hist,
            decisions_path=ceo_log_path,
            ceo_config=config.get("ceo_agent", {}),
            dry_run=args.dry_run,
        )
        if ceo_result["actions"] and not args.dry_run:
            save_history(history_path, live_hist)
        logger.info("CEO Summary: %s", ceo_result["summary"])

        logger.info(
            "Selected Type=%s | Hook=%s | Part-2=%s",
            chosen_type,
            chosen_hook,
            part2_target["topic"] if part2_target else "None",
        )

        stage = "trending_rss"
        used_topics = load_used_topics(used_topics_path)
        logger.info("[3/9] Scoring fresh USA consumer/pricing/tech RSS headlines...")
        trending_context = (
            ""
            if part2_target
            else fetch_trending_headlines(used_topics=used_topics, max_items=6, category=chosen_type)
        )

        # ------------------------------------------------------------------
        # AI QUALITY MANAGER APPROVAL LOOP (Generate -> Render -> Review -> Delete & Fix if Rejected)
        # ------------------------------------------------------------------
        manager_feedback = ""
        approved_meta = None
        approved_video: Path | None = None
        last_verdict: dict = {}

        for attempt in range(1, max_attempts + 1):
            logger.info("=== PRODUCTION ATTEMPT %d/%d ===", attempt, max_attempts)
            combined_feedback = strategy["feedback_text"]
            if manager_feedback:
                combined_feedback = f"{combined_feedback}\n\n{manager_feedback}"

            stage = f"script_generation_attempt_{attempt}"
            logger.info("[4/9] Generating word-to-word Real-Footage script (%s)...", chosen_type)
            meta = generate_short_script(
                config=config,
                used_topics=used_topics,
                analytics_feedback=combined_feedback,
                trending_context=trending_context,
            )
            logger.info("Topic: %s | Title: %s", meta["topic"], meta["title"])

            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            mp3_path = out_dir / f"voice_{stamp}_a{attempt}.mp3"
            captions_path = out_dir / f"captions_{stamp}_a{attempt}.json"
            storyboard_path = out_dir / f"storyboard_{stamp}_a{attempt}.json"
            video_path = out_dir / f"short_{stamp}_a{attempt}.mp4"
            atomic_write_json(storyboard_path, meta, create_backup=False)

            stage = f"voiceover_attempt_{attempt}"
            logger.info("[5/9] Generating neural voiceover & sentence-clean karaoke captions...")
            captions = generate_voiceover(
                script_text=meta["script"],
                mp3_path=mp3_path,
                captions_json_path=captions_path,
                voice=config.get("voice", "en-US-AndrewMultilingualNeural"),
                rate=config.get("voice_rate", "+6%"),
                pitch=config.get("voice_pitch", "+0Hz"),
                max_words_per_caption=int(video_cfg.get("max_words_per_caption", 3)),
            )

            stage = f"render_cinema_attempt_{attempt}"
            logger.info("[6/9] Fetching real HD clips & rendering 1080x1920 Cinema Short...")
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

            # Reload actual synced scenes with videoSrc flags from render_props.json for accurate review
            props_path = root / "remotion" / "render_props.json"
            rendered_scenes = safe_read_json(props_path, {}).get("scenes", meta.get("scenes", []))

            stage = f"quality_manager_attempt_{attempt}"
            logger.info("[7/9] AI Quality Manager inspecting rendered video (frames + audio + visual match)...")
            verdict = review_rendered_short(
                video_path=video_path,
                meta=meta,
                scenes=rendered_scenes,
                captions=captions,
                min_score=min_score,
            )
            last_verdict = verdict
            logger.info(
                "MANAGER VERDICT (attempt %d/%d): approved=%s | score=%.1f/10 | reviewer=%s | %s",
                attempt,
                max_attempts,
                verdict.get("approved"),
                float(verdict.get("score", 0.0)),
                verdict.get("reviewer", "?"),
                verdict.get("summary", ""),
            )

            if verdict.get("approved"):
                approved_meta = meta
                approved_video = video_path
                logger.info("APPROVED by AI Quality Manager! Proceeding to Unlisted -> Public pipeline.")
                break

            # REJECTED: Delete bad video immediately & feed exact fixes into next attempt!
            fixes = verdict.get("fixes_required") or ["Improve visual match and hook punchiness."]
            logger.warning("REJECTED by AI Quality Manager! Deleting bad video and fixing: %s", fixes)
            delete_rejected_artifacts(video_path, mp3_path, captions_path, storyboard_path)
            manager_feedback = (
                f"CRITICAL — AI QUALITY MANAGER REJECTED PREVIOUS ATTEMPT (score {verdict.get('score')}/10):\n"
                f"Verdict: {verdict.get('summary', '')}\n"
                f"YOU MUST FIX ALL OF THESE IN THIS NEW VERSION:\n"
                + "\n".join(f"  * {fx}" for fx in fixes)
            )

        if not approved_video or not approved_meta:
            msg = (
                f"AI Quality Manager rejected all {max_attempts} attempts "
                f"(last score: {last_verdict.get('score')}/10 — {last_verdict.get('summary')}). "
                f"No video was uploaded to YouTube."
            )
            logger.error(msg)
            send_failure_alert("quality_manager_rejected_all", msg)
            sys.exit(1)

        if args.dry_run:
            logger.info("[8/9] Dry-run enabled — APPROVED video ready locally: %s", approved_video.name)
            cleanup_temp_outputs(out_dir, keep_latest=2)
            return

        stage = "youtube_upload"
        wait_mins = int(os.environ.get("UNLISTED_WAIT_MINUTES", str(config.get("unlisted_wait_minutes", 12))))
        logger.info("[8/9] Uploading APPROVED Short as UNLISTED (%d min hold + check) -> PUBLIC...", wait_mins)
        merged_tags = list(dict.fromkeys(approved_meta.get("tags", []) + preset.get("default_tags", [])))[:15]
        history = load_history(history_path)
        result = upload_short(
            video_path=approved_video,
            title=approved_meta["title"],
            description=approved_meta["description"],
            tags=merged_tags,
            privacy_status=config.get("privacy_status", "public"),
            category_id=config.get("category_id", "27"),
            made_for_kids=bool(config.get("made_for_kids", False)),
            unlisted_wait_minutes=wait_mins,
            history=history,
            topic=approved_meta["topic"],
        )
        save_used_topic(used_topics_path, approved_meta["topic"])

        if part2_target:
            for item in history:
                if item.get("video_id") == part2_target.get("video_id"):
                    item["part2_created"] = True
        history.append(
            {
                "video_id": result.get("video_id", ""),
                "url": result.get("url", ""),
                "topic": approved_meta["topic"],
                "title": approved_meta["title"],
                "sources": approved_meta.get("sources", []),
                "video_type": chosen_type,
                "hook_style": chosen_hook,
                "is_part2": bool(part2_target),
                "part2_created": False,
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "privacy_status": result.get("privacy_status", "public"),
                "processing_status": result.get("processing_status", ""),
                "qc_score": last_verdict.get("score"),
                "metrics_status": "pending",
                "views": None,
                "likes": None,
                "comments": None,
                "score": 0,
            }
        )
        save_history(history_path, history)

        stage = "telegram_report"
        logger.info("[9/9] Sending optional Telegram digest...")
        send_telegram_report(
            title=f"[QC {last_verdict.get('score')}/10] {approved_meta['title']}",
            topic=f"[{chosen_type}] {approved_meta['topic']} | {ceo_result['summary']}",
            url=result.get("url", ""),
            hook_style=chosen_hook,
            is_part2=bool(part2_target),
            best_hook=f"{strategy['best_type']} / {strategy['best_hook']}",
            totals=strategy["totals"],
            privacy_status=result.get("privacy_status", "public"),
        )
        removed = cleanup_temp_outputs(out_dir, keep_latest=2)
        logger.info("Done! URL=%s (privacy=%s, qc_score=%s/10, cleaned=%d)", result["url"], result["privacy_status"], last_verdict.get("score"), removed)
    except Exception as exc:
        logger.error("Pipeline failed at stage '%s': %s", stage, exc)
        send_failure_alert(stage, str(exc))
        sys.exit(1)


if __name__ == "__main__":
    main()
