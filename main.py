"""End-to-end daily 2D animated YouTube Shorts generator & uploader."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from src.generate_script import generate_short_script, load_used_topics, save_used_topic
from src.generate_voice import generate_voiceover
from src.render_video import render_short_video
from src.upload_youtube import upload_short


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily Zero-Cost 2D Animated YouTube Shorts Automation")
    parser.add_argument("--dry-run", action="store_true", help="Generate video locally without uploading to YouTube")
    parser.add_argument("--config", default="config.json", help="Path to config.json")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    config = json.loads((root / args.config).read_text(encoding="utf-8"))
    used_topics_path = root / "used_topics.json"
    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    preset_name = config.get("preset", "money_traps")
    preset = config["presets"][preset_name]
    video_cfg = config["video"]

    print(f"[1/4] Generating fresh 2D animated script & scenes ({preset_name})...")
    used_topics = load_used_topics(used_topics_path)
    meta = generate_short_script(config=config, used_topics=used_topics)
    print(f"      Topic: {meta['topic']}")
    print(f"      Title: {meta['title']}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    mp3_path = out_dir / f"voice_{stamp}.mp3"
    captions_path = out_dir / f"captions_{stamp}.json"
    video_path = out_dir / f"short_{stamp}.mp4"

    print("[2/4] Generating neural voiceover & synced captions via edge-tts...")
    captions = generate_voiceover(
        script_text=meta["script"],
        mp3_path=mp3_path,
        captions_json_path=captions_path,
        voice=config.get("voice", "en-US-AndrewMultilingualNeural"),
        rate=config.get("voice_rate", "+2%"),
        pitch=config.get("voice_pitch", "+0Hz"),
        max_words_per_caption=video_cfg.get("max_words_per_caption", 4),
    )

    print("[3/4] Rendering 1080x1920 2D animated video via Pillow + NumPy + FFmpeg...")
    render_short_video(
        audio_path=mp3_path,
        captions=captions,
        output_mp4=video_path,
        badge_text=preset["badge"],
        hook_headline=meta["hook_headline"],
        brand_tag=video_cfg.get("brand_tag", "@PanchamDocs"),
        scenes=meta.get("scenes", []),
        accent_hex=preset.get("accent_hex", "#F59E0B"),
        secondary_hex=preset.get("secondary_hex", "#38BDF8"),
        alert_hex=preset.get("alert_hex", "#EF4444"),
        bg_top_hex=preset.get("bg_top_hex", "#070B14"),
        bg_bottom_hex=preset.get("bg_bottom_hex", "#111827"),
        width=video_cfg.get("width", 1080),
        height=video_cfg.get("height", 1920),
        fps=video_cfg.get("fps", 30),
    )
    print(f"      Rendered: {video_path}")

    if args.dry_run:
        print("[4/4] Dry-run enabled — skipping YouTube upload.")
        return

    print("[4/4] Uploading Short to YouTube via YouTube Data API v3...")
    merged_tags = list(dict.fromkeys(meta.get("tags", []) + preset.get("default_tags", [])))
    result = upload_short(
        video_path=video_path,
        title=meta["title"],
        description=meta["description"],
        tags=merged_tags,
        privacy_status=config.get("privacy_status", "private"),
        category_id=config.get("category_id", "27"),
        made_for_kids=config.get("made_for_kids", False),
    )
    save_used_topic(used_topics_path, meta["topic"])
    print(f"      Uploaded successfully: {result['url']} (privacy={result['privacy_status']})")


if __name__ == "__main__":
    main()
