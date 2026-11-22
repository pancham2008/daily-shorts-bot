"""Self-improving, trend-aware daily 6:00 AM IST YouTube Shorts autopilot."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from src.analyze_performance import analyze_channel_performance, load_history, save_history
from src.fetch_trending import fetch_trending_headlines
from src.generate_script import generate_short_script, load_used_topics, save_used_topic
from src.generate_voice import generate_voiceover
from src.render_video import render_short_video
from src.upload_youtube import upload_short


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily 6:00 AM IST Trend-Aware Self-Improving YouTube Shorts Autopilot")
    parser.add_argument("--dry-run", action="store_true", help="Generate video locally without uploading to YouTube")
    parser.add_argument("--config", default="config.json", help="Path to config.json")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    config = json.loads((root / args.config).read_text(encoding="utf-8"))
    used_topics_path = root / "used_topics.json"
    history_path = root / "video_history.json"
    report_path = root / "performance_report.json"
    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset_name = config.get("preset", "money_traps")
    preset = config["presets"][preset_name]
    video_cfg = config["video"]

    print("[1/6] Analyzing past uploaded Shorts (views, likes, comments)...")
    analytics_feedback = analyze_channel_performance(history_path=history_path, report_path=report_path)

    used_topics = load_used_topics(used_topics_path)
    print("[2/6] Fetching fresh trending USA consumer/pricing/tech RSS headlines...")
    trending_context = fetch_trending_headlines(used_topics=used_topics, max_items=6)
    print(f"      Trending headlines loaded: {'yes' if trending_context else 'fallback to evergreen'}")

    print(f"[3/6] Generating trend-aware 2D Cinema script ({preset_name})...")
    meta = generate_short_script(
        config=config,
        used_topics=used_topics,
        analytics_feedback=analytics_feedback,
        trending_context=trending_context,
    )
    print(f"      Topic: {meta['topic']}")
    print(f"      Title: {meta['title']}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    mp3_path = out_dir / f"voice_{stamp}.mp3"
    captions_path = out_dir / f"captions_{stamp}.json"
    video_path = out_dir / f"short_{stamp}.mp4"

    print("[4/6] Generating neural voiceover & word-level captions via edge-tts...")
    captions = generate_voiceover(
        script_text=meta["script"],
        mp3_path=mp3_path,
        captions_json_path=captions_path,
        voice=config.get("voice", "en-US-AndrewMultilingualNeural"),
        rate=config.get("voice_rate", "+9%"),
        pitch=config.get("voice_pitch", "+0Hz"),
        max_words_per_caption=video_cfg.get("max_words_per_caption", 3),
    )

    print("[5/6] Rendering 1080x1920 2D Paper-Cutout Cinema video + sidechain BGM + SFX...")
    render_short_video(
        audio_path=mp3_path,
        captions=captions,
        output_mp4=video_path,
        badge_text=preset["badge"],
        hook_headline=meta["hook_headline"],
        brand_tag=video_cfg.get("brand_tag", "@PanchamDocs"),
        scenes=meta.get("scenes", []),
        bgm_volume=video_cfg.get("bgm_volume", 0.16),
        width=video_cfg.get("width", 1080),
        height=video_cfg.get("height", 1920),
        fps=video_cfg.get("fps", 24),
    )

    if args.dry_run:
        print("[6/6] Dry-run enabled — skipping YouTube upload.")
        return

    print("[6/6] Uploading PUBLIC Short to YouTube via YouTube Data API v3...")
    merged_tags = list(dict.fromkeys(meta.get("tags", []) + preset.get("default_tags", [])))[:15]
    result = upload_short(
        video_path=video_path,
        title=meta["title"],
        description=meta["description"],
        tags=merged_tags,
        privacy_status=config.get("privacy_status", "public"),
        category_id=config.get("category_id", "27"),
        made_for_kids=config.get("made_for_kids", False),
    )
    save_used_topic(used_topics_path, meta["topic"])

    history = load_history(history_path)
    history.append(
        {
            "video_id": result.get("video_id", ""),
            "url": result.get("url", ""),
            "topic": meta["topic"],
            "title": meta["title"],
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
            "views": 0,
            "likes": 0,
            "comments": 0,
            "score": 0,
        }
    )
    save_history(history_path, history)
    print(f"      Uploaded successfully: {result['url']} (privacy={result['privacy_status']})")


if __name__ == "__main__":
    main()
