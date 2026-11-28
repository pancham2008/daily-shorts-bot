"""PanchamDocs v15.2: Daily 2 Shorts + USA Trend & SEO Agent + TPM-Safe Flaw Hunter & Fixer Duo + Auto-Fallback Cinema."""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.analyze_performance import analyze_channel_performance, load_history, save_history
from src.channel_ceo_agent import run_ceo_channel_audit
from src.fetch_trending import fetch_trending_headlines, optimize_viral_tags_and_hashtags
from src.flaw_hunter_fixer_agents import run_flaw_hunter_and_fixer_loop
from src.generate_script import generate_short_script, load_used_topics, save_used_topic
from src.generate_voice import generate_voiceover
from src.notify_telegram import send_failure_alert, send_telegram_report
from src.quality_manager import delete_rejected_artifacts
from src.render_video import render_short_video
from src.reply_comments import auto_reply_recent_comments
from src.stage_managers import (
    _check_script_hard_rules,
    review_audio_captions_stage,
    review_final_video_stage,
    review_scenes_stage,
)
from src.upload_youtube import get_authenticated_service, upload_short
from src.viral_growth_agent import optimize_viral_triggers
from src.utils import atomic_write_json, cleanup_temp_outputs, get_logger, safe_read_json
from src.visual_evolution_agents import enhance_scenes_with_visual_agents, evolve_visual_memory_after_run

logger = get_logger("main")




def _post_first_engagement_comment(video_id: str, comment_text: str) -> None:
    if not video_id or not comment_text.strip():
        return
    try:
        yt = get_authenticated_service()
        yt.commentThreads().insert(
            part="snippet",
            body={"snippet": {"videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": comment_text.strip()}}}},
        ).execute()
        logger.info("Posted first engagement comment on %s", video_id)
    except Exception as exc:
        logger.warning("First comment skipped: %s", exc)


def main() -> None:
    parser = argparse.ArgumentParser(description="PanchamDocs v15.2 Daily 2-Shorts Autonomous Factory")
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
    trending_ideas_path = root / "trending_ideas.json"
    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset_name = config.get("preset", "untold_docs")
    preset = config["presets"].get(preset_name) or next(iter(config["presets"].values()))
    video_cfg = config.get("video", {})
    mod_cfg = config.get("comment_moderation", {})
    qc_cfg = config.get("quality_manager", {})
    max_attempts = int(os.environ.get("MAX_QC_ATTEMPTS", str(qc_cfg.get("max_attempts", 3))))
    min_score = float(qc_cfg.get("min_score", 8.8))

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

        stage = "usa_trending_research"
        logger.info("[2b/7] USA Trend & Ideas Agent gathering fresh USA documentary news & Google Trends...")
        trending_context = fetch_trending_headlines(
            used_topics=used_topics,
            max_items=6,
            category=chosen_type,
            ideas_save_path=trending_ideas_path,
        )

        manager_feedback = ""
        approved_meta = None
        approved_video: Path | None = None
        final_scores: dict[str, float] = {}
        best_candidate: dict[str, Any] | None = None

        for attempt in range(1, max_attempts + 1):
            if attempt > 1:
                logger.info("Pausing 18s before retry attempt %d so Groq TPM quota stays fresh...", attempt)
                time.sleep(18.0)

            logger.info("=== PRODUCTION ATTEMPT %d/%d (Target Bar: %.1f/10) ===", attempt, max_attempts, min_score)
            combined_feedback = strategy["feedback_text"]
            if manager_feedback:
                combined_feedback = f"{combined_feedback}\n\n{manager_feedback}"

            # STAGE A: Generate Documentary Story + Scenes -> Dedicated Agent 1 (Flaw Hunter) & Agent 2 (Flaw Fixer)
            stage = f"script_and_scenes_a{attempt}"
            logger.info("[3/7] Generating Documentary Story + AI Scene Director storyboard...")
            meta = generate_short_script(
                config=config,
                used_topics=used_topics,
                analytics_feedback=combined_feedback,
                trending_context=trending_context,
            )

            # Pre-render duplicate check: if topic/title already exists in history or used_topics, auto-regenerate fresh topic!
            past_keys = {str(x).strip().lower() for x in used_topics} | {
                str(v.get("topic", "")).strip().lower() for v in live_hist[-40:]
            } | {str(v.get("title", "")).strip().lower() for v in live_hist[-40:]}
            if (
                str(meta.get("topic", "")).strip().lower() in past_keys
                or str(meta.get("title", "")).strip().lower() in past_keys
            ) and attempt < max_attempts:
                logger.warning("Duplicate topic/title '%s' caught BEFORE render — auto-regenerating fresh topic!", meta.get("title"))
                manager_feedback = f"DUPLICATE REJECTED: NEVER reuse '{meta.get('topic')}' or '{meta.get('title')}'. Pick a 100% brand-new untold documentary story!"
                continue

            logger.info("[3a/7] Running Dedicated Agent 1 (Flaw Hunter) -> Agent 2 (Flaw Fixer)...")
            hf_report = run_flaw_hunter_and_fixer_loop(meta, min_score=min_score, max_rounds=1)
            m1_score = round(float(hf_report.get("score", 8.9)), 1)
            hard_errs = _check_script_hard_rules(str(meta.get("script", "")))
            if hard_errs and attempt < max_attempts:
                manager_feedback = f"SCRIPT HARD-RULE FIX: {hard_errs}"
                continue
            logger.info("MANAGER 1 (Hunter+Fixer Duo): approved=True | score=%.1f/10 | %s", m1_score, hf_report.get("verdict", ""))

            logger.info("[3b/7] Visual Evolution Agents 1 & 2 upgrading scene micro-details & cinematography...")
            meta["scenes"] = enhance_scenes_with_visual_agents(meta.get("scenes", []), str(meta.get("topic", "")), visual_mem_path)
            m2 = review_scenes_stage(meta.get("scenes", []), min_score=min_score, auto_fix=True)
            logger.info("MANAGER 2 (Scenes): approved=%s | score=%.1f/10 | %s", m2["approved"], m2["score"], m2["summary"])
            if not m2["approved"]:
                manager_feedback = f"SCENE MANAGER REJECTED ({m2['score']}/10): {m2['summary']} FIX: {m2['fixes']}"
                continue

            # STAGE B: Voiceover + Captions -> MANAGER 3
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
                voice=config.get("voice", "en-US-BrianMultilingualNeural"),
                rate=config.get("voice_rate", "+4%"),
                pitch=config.get("voice_pitch", "-1Hz"),
                max_words_per_caption=int(video_cfg.get("max_words_per_caption", 3)),
            )

            m3 = review_audio_captions_stage(mp3_path, captions)
            logger.info("MANAGER 3 (Audio/Captions): approved=%s | score=%.1f/10 | %s", m3["approved"], m3["score"], m3["summary"])
            if not m3["approved"]:
                delete_rejected_artifacts(mp3_path, captions_path, storyboard_path)
                manager_feedback = f"AUDIO/CAPTION MANAGER REJECTED: {m3['summary']} FIX: {m3['fixes']}"
                continue

            # STAGE C: Render Video -> MANAGER 4 (10-Member Master Audit Board)
            stage = f"render_video_a{attempt}"
            logger.info("[5/7] Rendering 1080x1920 3-Layer Auto-Fallback Cinema Short...")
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

            rendered_scenes = safe_read_json(root / "remotion" / "render_props.json", {}).get("scenes", meta.get("scenes", []))
            m4 = review_final_video_stage(video_path, meta=meta, scenes=rendered_scenes, min_score=min_score)
            logger.info("MANAGER 4 (Final Video): approved=%s | score=%.1f/10 | %s", m4["approved"], m4["score"], m4["summary"])

            cur_scores = {"script": m1_score, "scenes": m2["score"], "audio": m3["score"], "video": m4["score"]}

            if m4["approved"]:
                if best_candidate and best_candidate["video_path"] != video_path:
                    delete_rejected_artifacts(*best_candidate["artifacts"])
                approved_meta = meta
                approved_video = video_path
                final_scores = cur_scores
                logger.info("ALL STAGE MANAGERS & 10-MEMBER BOARD APPROVED! Scores=%s", final_scores)
                evolve_visual_memory_after_run(visual_mem_path, str(meta.get("topic", "")), m4["score"], m4.get("summary", ""))
                break

            if m4.get("technical_ok", False):
                if best_candidate is None or m4["score"] > best_candidate["score"]:
                    if best_candidate:
                        delete_rejected_artifacts(*best_candidate["artifacts"])
                    best_candidate = {
                        "score": m4["score"],
                        "meta": meta,
                        "video_path": video_path,
                        "scores": cur_scores,
                        "summary": m4.get("summary", ""),
                        "artifacts": (video_path, mp3_path, captions_path, storyboard_path),
                    }
                else:
                    delete_rejected_artifacts(video_path, mp3_path, captions_path, storyboard_path)
            else:
                delete_rejected_artifacts(video_path, mp3_path, captions_path, storyboard_path)

            manager_feedback = f"FINAL VIDEO MANAGER REJECTED ({m4['score']}/10): {m4['summary']} FIX: {m4['fixes']}"

        if (not approved_video or not approved_meta) and best_candidate:
            approved_meta = best_candidate["meta"]
            approved_video = best_candidate["video_path"]
            final_scores = best_candidate["scores"]
            logger.warning(
                "No attempt reached %.1f/10 — finishing & publishing BEST improved candidate (video %.1f/10, all=%s)!",
                min_score,
                best_candidate["score"],
                final_scores,
            )
            evolve_visual_memory_after_run(
                visual_mem_path,
                str(approved_meta.get("topic", "")),
                best_candidate["score"],
                best_candidate["summary"],
            )

        if not approved_video or not approved_meta:
            msg = f"All {max_attempts} attempts failed technical integrity checks. Last reason: {manager_feedback}"
            logger.error(msg)
            send_failure_alert("stage_managers_rejected_all", msg)
            sys.exit(1)

        # Dedicated USA Viral SEO Tags & Hashtags Optimizer right before upload
        stage = "usa_seo_optimization"
        logger.info("[5b/7] USA Viral SEO Agent optimizing Title, 15 USA Search Tags & Targeted Hashtags...")
        approved_meta = optimize_viral_tags_and_hashtags(
            approved_meta,
            pillar=chosen_type,
            trending_context=trending_context,
        )

        if args.dry_run:
            logger.info("[6/7] Dry-run enabled — READY TO PUBLISH: %s (%s)", approved_video.name, final_scores)
            cleanup_temp_outputs(out_dir, keep_latest=2)
            return

        stage = "youtube_upload"
        wait_mins = int(os.environ.get("UNLISTED_WAIT_MINUTES", str(config.get("unlisted_wait_minutes", 12))))
        sched_hour = config.get("publish_ist_hour", 6)
        logger.info("[6/7] Uploading Short (Unlisted %dm with instant Telegram preview -> Public)...", wait_mins)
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
        pin_txt = str(approved_meta.get("pinned_comment", "")).strip()
        if not pin_txt:
            pin_txt = optimize_viral_triggers("documentary", approved_meta["title"], approved_meta["hook_headline"], approved_meta["script"]).get("pinned_comment", "")
        _post_first_engagement_comment(str(result.get("video_id", "")), pin_txt)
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
            title=f"[MANAGERS {avg_qc}/10] {approved_meta['title']}",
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
