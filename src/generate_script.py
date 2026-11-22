"""Generate a fresh, non-repeating YouTube Shorts script & metadata via Groq Free Tier (or Gemini)."""

import json
import os
import urllib.request
from pathlib import Path
from typing import Any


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


def _call_groq(api_key: str, prompt: str) -> str:
    models = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    last_err = None
    for model in models:
        payload = json.dumps(
            {
                "model": model,
                "messages": [
                    {"role": "system", "content": "You are a YouTube Shorts scriptwriter. Always reply with strictly valid JSON."},
                    {"role": "user", "content": prompt},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.9,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "daily-shorts-bot/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Groq API call failed: {last_err}")


def generate_short_script(config: dict[str, Any], used_topics: list[str]) -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("API key secret (GEMINI_API_KEY) is missing.")

    preset_name = config.get("preset", "horror")
    preset = config["presets"].get(preset_name, config["presets"]["horror"])
    niche_desc = config.get("custom_niche", "").strip() or preset["niche_prompt"]
    language = config.get("language", "English")

    recent_topics = used_topics[-60:]
    avoid_block = "\n".join(f"- {t}" for t in recent_topics) if recent_topics else "None yet."

    prompt = f"""Create ONE brand-new YouTube Short concept and spoken voiceover script.

Niche & Style:
{niche_desc}

Language: {language}

Previously used topics (DO NOT repeat any of these):
{avoid_block}

Rules:
1. First sentence must be an immediate 2-second pattern-interrupt hook (no "Hey guys", no "Welcome back").
2. Spoken script must be pure narration text ready for TTS (no stage directions, no brackets, no emojis, no markdown).
3. Target 50 to 75 seconds spoken duration (120 to 165 words).
4. Title must be under 75 characters, punchy, and end with #Shorts.

Return strictly valid JSON with keys:
- "topic": short unique topic name (3-8 words)
- "title": YouTube Shorts title (under 75 chars, ending with #Shorts)
- "hook_headline": 3-6 word uppercase hook banner for the top of the video
- "script": full clean spoken voiceover text
- "description": 2-3 sentence YouTube description with 3-5 relevant hashtags
- "tags": list of 6-10 concise YouTube keyword tags (no # symbol)
"""

    if api_key.startswith("gsk_"):
        raw_text = _call_groq(api_key, prompt)
    else:
        from google import genai
        from google.genai import types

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

    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`").replace("json\n", "", 1).strip()

    data = json.loads(raw_text)
    for key in ["topic", "title", "hook_headline", "script", "description", "tags"]:
        if key not in data or not data[key]:
            raise ValueError(f"LLM response missing required field: {key}")

    if "#shorts" not in data["title"].lower():
        data["title"] = f"{data['title'][:66].strip()} #Shorts"

    return data
