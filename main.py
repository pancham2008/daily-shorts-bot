"""PanchamDocs v9: 5 Strict AI Managers (Script, Scene, Audio/Caption, Video, CEO) + Early 4 AM IST Prep -> 6 AM IST Publish."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.analyze_performance import analyze_channel_performance, load_history, save_history
from src.channel_ceo_agent import run_ceo_channel_audit
from src.generate_script import generate_short_script, load_used_topics, save_used_topic
from src.generate_voice import generate_voiceover
from src.notify_telegram import send_failure_alert, send_telegram_report
from src.quality_manager import delete_rejected_artifacts
from src.render_video import render_short_video
from src.reply_comments import auto_reply_recent_comments
from src.stage_managers import (
    review_audio_captions_stage,
    review_final_video_stage,
    review_scenes_stage,
    review_script_stage,
)
from src.upload_youtube import upload_short
from src.visual_evolution_agents import enhance_scenes_with_visual_agents, evolve_visual_memory_after_run
from src.utils import atomic_write_json, cleanup_temp_outputs, get_logger, safe_read_json

logger = get_logger("main")


def main() -> None:
    parser = argparse.ArgumentParser(description="PanchamDocs v9 Multi-Manager Autonomous Shorts Factory")
    parser.add_argument("--dry-run", action="store_true", help="Generate & review locally without uploading to YouTube")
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
    visual_mem_path = root / "visual_memory.json"
    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset_name = config.get("preset", "weird_stories")
    preset = config["presets"].get(preset_name) or next(iter(config["presets"].values()))
    video_cfg = config.get("video", {})
    mod_cfg = config.get("comment_moderation", {})
    qc_cfg = config.get("quality_manager", {})
    max_attempts = int(os.environ.get("MAX_QC_ATTEMPTS", str(qc_cfg.get("max_attempts", 3))))
    min_score = float(qc_cfg.get("min_score", 8.5))

    stage = "init"
    try:
        stage = "comments"
        past_videos = load_history(history_path)
        logger.info("[1/7] Moderating viewer comments on recent Shorts...")
        viewer_questions = auto_reply_recent_comments(
            past_videos,
            replied_path,
            max_replies_per_run=int(mod_cfg.get("max_replies_per_run", 8)),
            enabled=bool(mod_cfg.get("enabled", True)),
        )

        stage = "analytics_and_ceo"
        logger.info("[2/7] Running Analytics + AI Channel CEO Agent (Manager 5)...")
        strategy = analyze_channel_performance(
            history_path=history_path,
            report_path=report_path,
            strategy_path=strategy_path,
            viewer_questions=viewer_questions,
        )
        live_hist = load_history(history_path)
        ceo_result = run_ceo_channel_audit(
            videos=live_hist,
            decisions_path=ceo_log_path,
            ceo_config=config.get("ceo_agent", {}),
            dry_run=args.dry_run,
        )
        if ceo_result["actions"] and not args.dry_run:
            save_history(history_path, live_hist)
        logger.info("CEO Agent: %s", ceo_result["summary"])

        chosen_type = strategy["chosen_type"]
        chosen_hook = strategy["chosen_hook"]
        part2_target = strategy["part2_target"]
        used_topics = load_used_topics(used_topics_path)

        # ------------------------------------------------------------------
        # STRICT 4-MANAGER STAGE-GATE LOOP (Min Score 8.5/10 at EVERY stage!)
        # ------------------------------------------------------------------
        manager_feedback = ""
        approved_meta = None
        approved_video: Path | None = None
        final_scores: dict[str, float] = {}

        for attempt in range(1, max_attempts + 1):
            logger.info("=== STRICT PRODUCTION ATTEMPT %d/%d (Min Bar: %.1f/10) ===", attempt, max_attempts, min_score)
            combined_feedback = strategy["feedback_text"]
            if manager_feedback:
                combined_feedback = f"{combined_feedback}\n\n{manager_feedback}"

            # STAGE A: Script + Scene Generation -> MANAGER 1 (Script) & MANAGER 2 (Scene Accuracy)
            stage = f"script_and_scenes_a{attempt}"
            logger.info("[3/7] Generating Weird Story + AI Scene Director storyboard...")
            meta = generate_short_script(
                config=config,
                used_topics=used_topics,
                analytics_feedback=combined_feedback,
                trending_context="",
            )

            m1 = review_script_stage(meta, min_score=min_score)
            logger.info("MANAGER 1 (Script): approved=%s | score=%.1f/10 | %s", m1["approved"], m1["score"], m1["summary"])
            if not m1["approved"]:
                manager_feedback = f"SCRIPT MANAGER REJECTED ({m1['score']}/10): {m1['summary']} FIX: {m1['fixes']}"
                continue

            logger.info("[3b/7] Visual Evolution Agents 1 & 2 upgrading scene micro-details & cinematography...")
            meta["scenes"] = enhance_scenes_with_visual_agents(meta.get("scenes", []), str(meta.get("topic", "")), visual_mem_path)
            m2 = review_scenes_stage(meta.get("scenes", []), min_score=min_score)
            logger.info("MANAGER 2 (Scenes): approved=%s | score=%.1f/10 | %s", m2["approved"], m2["score"], m2["summary"])
            if not m2["approved"]:
                manager_feedback = f"SCENE MANAGER REJECTED ({m2['score']}/10): {m2['summary']} FIX: {m2['fixes']}"
                continue

            # STAGE B: Voiceover + Captions -> MANAGER 3 (Audio & Caption Integrity)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            mp3_path = out_dir / f"voice_{stamp}_a{attempt}.mp3"
            captions_path = out_dir / f"captions_{stamp}_a{attempt}.json"
            storyboard_path = out_dir / f"storyboard_{stamp}_a{attempt}.json"
            video_path = out_dir / f"short_{stamp}_a{attempt}.mp4"
            atomic_write_json(storyboard_path, meta, create_backup=False)

            stage = f"audio_captions_a{attempt}"
            logger.info("[4/7] Synthesizing voiceover & karaoke captions...")
            captions = generate_voiceover(
                script_text=meta["script"],
                mp3_path=mp3_path,
                captions_json_path=captions_path,
                voice=config.get("voice", "en-US-AndrewMultilingualNeural"),
                rate=config.get("voice_rate", "+6%"),
                pitch=config.get("voice_pitch", "+0Hz"),
                max_words_per_caption=int(video_cfg.get("max_words_per_caption", 3)),
            )

            m3 = review_audio_captions_stage(mp3_path, captions)
            logger.info("MANAGER 3 (Audio/Captions): approved=%s | score=%.1f/10 | %s", m3["approved"], m3["score"], m3["summary"])
            if not m3["approved"]:
                delete_rejected_artifacts(mp3_path, captions_path, storyboard_path)
                manager_feedback = f"AUDIO/CAPTION MANAGER REJECTED: {m3['summary']} FIX: {m3['fixes']}"
                continue

            # STAGE C: Render Video -> MANAGER 4 (Final Video Quality Gate)
            stage = f"render_video_a{attempt}"
            logger.info("[5/7] Rendering 1080x1920 Vintage Paper-Cutout Short...")
            render_short_video(
                audio_path=mp3_path,
                captions=captions,
                output_mp4=video_path,
                badge_text=preset["badge"],
                hook_headline=meta["hook_headline"],
                location_stamp=meta.get("location_stamp", ""),
                brand_tag=video_cfg.get("brand_tag", "@PanchamDocs"),
                scenes=meta.get("scenes", []),
                bgm_volume=float(video_cfg.get("bgm_volume", 0.16)),
                gl_renderer=str(video_cfg.get("gl_renderer", "swangle")),
            )

            rendered_scenes = safe_read_json(root / 'remotion' / 'render_props.json', {}).get('scenes', meta.get('scenes', []))
            m4 = review_final_video_stage(video_path, meta=meta, scenes=rendered_scenes, min_score=min_score)
            logger.info("MANAGER 4 (Final Video): approved=%s | score=%.1f/10 | %s", m4["approved"], m4["score"], m4["summary"])
            if not m4["approved"]:
                delete_rejected_artifacts(video_path, mp3_path, captions_path, storyboard_path)
                manager_feedback = f"FINAL VIDEO MANAGER REJECTED: {m4['summary']} FIX: {m4['fixes']}"
                continue

            approved_meta = meta
            approved_video = video_path
            final_scores = {"script": m1["score"], "scenes": m2["score"], "audio": m3["score"], "video": m4["score"]}
            logger.info("ALL STAGE MANAGERS & 10-MEMBER BOARD APPROVED! Scores=%s", final_scores)
            evolve_visual_memory_after_run(visual_mem_path, str(meta.get("topic", "")), m4["score"], m4.get("summary", ""))
            break

        if not approved_video or not approved_meta:
            msg = f"Stage Managers rejected all {max_attempts} attempts (min bar {min_score}/10). Last reason: {manager_feedback}"
            logger.error(msg)
            send_failure_alert("stage_managers_rejected_all", msg)
            sys.exit(1)

        if args.dry_run:
            logger.info("[6/7] Dry-run enabled — ALL 4 MANAGERS APPROVED: %s (%s)", approved_video.name, final_scores)
            cleanup_temp_outputs(out_dir, keep_latest=2)
            return

        stage = "youtube_upload"
        wait_mins = int(os.environ.get("UNLISTED_WAIT_MINUTES", str(config.get("unlisted_wait_minutes", 12))))
        sched_hour = config.get("publish_ist_hour", 6)
        logger.info("[6/7] Uploading APPROVED Short (Early 4AM run -> Scheduled 6AM IST | Manual run -> Unlisted %dm -> Public)...", wait_mins)
        merged_tags = list(dict.fromkeys(approved_meta.get("tags", []) + preset.get("default_tags", [])))[:15]
        history = load_history(history_path)
        result = upload_short(
            video_path=approved_video,
            title=approved_meta["title"],
            description=approved_meta["description"],
            tags=merged_tags,
            privacy_status=config.get("privacy_status", "public"),
            category_id=config.get("category_id", "24"),
            made_for_kids=bool(config.get("made_for_kids", False)),
            unlisted_wait_minutes=wait_mins,
            schedule_ist_hour=sched_hour,
            history=history,
            topic=approved_meta["topic"],
        )
        save_used_topic(used_topics_path, approved_meta["topic"])

        history.append(
            {
                "video_id": result.get("video_id", ""),
                "url": result.get("url", ""),
                "topic": approved_meta["topic"],
                "title": approved_meta["title"],
                "video_type": chosen_type,
                "hook_style": chosen_hook,
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "privacy_status": result.get("privacy_status", "public"),
                "processing_status": result.get("processing_status", ""),
                "manager_scores": final_scores,
                "metrics_status": "pending",
                "views": None,
                "likes": None,
                "comments": None,
                "score": 0,
            }
        )
        save_history(history_path, history)

        stage = "telegram_report"
        logger.info("[7/7] Sending Telegram CEO & Stage-Manager Report...")
        avg_qc = round(sum(final_scores.values()) / max(1, len(final_scores)), 1)
        send_telegram_report(
            title=f"[ALL 4 MANAGERS {avg_qc}/10] {approved_meta['title']}",
            topic=f"[{chosen_type}] {approved_meta['topic']} | {ceo_result['summary']}",
            url=result.get("url", ""),
            hook_style=chosen_hook,
            is_part2=bool(part2_target),
            best_hook=f"{strategy['best_type']} / {strategy['best_hook']}",
            totals=strategy["totals"],
            privacy_status=result.get("processing_status", result.get("privacy_status", "public")),
        )
        cleanup_temp_outputs(out_dir, keep_latest=2)
        logger.info("Done! URL=%s | Status=%s", result["url"], result.get("processing_status"))
    except Exception as exc:
        logger.error("Pipeline failed at stage '%s': %s", stage, exc)
        send_failure_alert(stage, str(exc))
        sys.exit(1)


if __name__ == "__main__":
    main()
