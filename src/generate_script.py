"""Generate a fresh, non-repeating YouTube Shorts script & metadata via Gemini Free Tier."""

import json
import os
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types


def load_used_topics(path: Path) -> list[str]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("topics", []))


def save_used_topic(path: Path, topic: str) -> None:
    topics = load_used_topics(path)
    if topic not in topics:
        topics.append(topic)
    path.write_text(json.dumps({"topics": topics}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def generate_short_script(config: dict[str, Any], used_topics: list[str]) -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is missing.")

    preset_name = config.get("preset", "horror")
    preset = config["presets"].get(preset_name, config["presets"]["horror"])
    niche_desc = config.get("custom_niche", "").strip() or preset["niche_prompt"]
    language = config.get("language", "English")

    recent_topics = used_topics[-60:]
    avoid_block = "\n".join(f"- {t}" for t in recent_topics) if recent_topics else "None yet."

    prompt = f"""You are an elite YouTube Shorts scriptwriter.
Create ONE brand-new YouTube Short concept and spoken voiceover script.

Niche & Style:
{niche_desc}

Language: {language}

Previously used topics (DO NOT repeat or closely duplicate any of these):
{avoid_block}

Rules:
1. First sentence must be an immediate 2-second pattern-interrupt hook (no "Hey guys", no "Welcome back").
2. Spoken script must be pure narration text ready for TTS (no stage directions, no bracketed cues, no emojis, no markdown).
3. Keep sentences crisp and rhythmic for vertical kinetic-typography captions.
4. Target 50 to 75 seconds spoken duration (120 to 165 words).
5. Title must be under 75 characters, punchy, and include #Shorts at the end.

Return strictly valid JSON with keys:
- "topic": short unique topic name (3-8 words)
- "title": YouTube Shorts title (under 75 chars, ending with #Shorts)
- "hook_headline": 3-6 word uppercase hook banner for the top of the video
- "script": full clean spoken voiceover text
- "description": 2-3 sentence YouTube description with 3-5 relevant hashtags
- "tags": list of 6-10 concise YouTube keyword tags (no # symbol)
"""

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=config.get("gemini_model", "gemini-2.5-flash"),
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.9,
        ),
    )

    raw_text = (response.text or "").strip()
    data = json.loads(raw_text)

    required = ["topic", "title", "hook_headline", "script", "description", "tags"]
    for key in required:
        if key not in data or not data[key]:
            raise ValueError(f"Gemini response missing required field: {key}")

    if "#shorts" not in data["title"].lower():
        data["title"] = f"{data['title'][:66].strip()} #Shorts"

    return data
