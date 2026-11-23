"""Generate weird, hilariously engaging English YouTube Shorts stories (95-115 words) + run AI Scene Director Manager."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

from src.scene_director import direct_scenes_for_script
from src.utils import atomic_write_json, get_logger, retry_with_backoff, safe_read_json

logger = get_logger("script_gen")


def load_used_topics(path: Path) -> list[str]:
    data = safe_read_json(path, {"topics": []})
    return list(data.get("topics", []))


def save_used_topic(path: Path, topic: str) -> None:
    topics = load_used_topics(path)
    if topic and topic not in topics:
        topics.append(topic)
    atomic_write_json(path, {"topics": topics})


def _extract_json_text(raw: str) -> str:
    txt = (raw or "").strip()
    if "```" in txt:
        for part in txt.split("```"):
            s = part.strip()
            if s.startswith("json"):
                s = s[4:].strip()
            if s.startswith("{") and s.endswith("}"):
                return s
    start, end = txt.find("{"), txt.rfind("}")
    return txt[start : end + 1] if start != -1 and end > start else txt


def _parse_json_lenient(raw: str) -> dict[str, Any]:
    extracted = _extract_json_text(raw)
    if not extracted:
        raise ValueError("Empty LLM content")
    cleaned = re.sub(r",\s*([}\]])", r"\1", extracted)
    return json.loads(cleaned, strict=False)


def _call_groq(api_key: str, prompt: str) -> dict[str, Any]:
    models = [
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
        "llama-3.1-8b-instant",
        "qwen/qwen3.8-27b",
    ]
    last_err = None
    for model in models:
        def _do_req() -> dict[str, Any]:
            payload = json.dumps(
                {
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a hilarious, addictive viral YouTube Shorts storyteller. Return ONLY one compact, valid JSON object with no markdown.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.92,
                    "max_tokens": 2200,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "daily-shorts-bot/8.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                content = body["choices"][0]["message"].get("content") or ""
                parsed = _parse_json_lenient(content)
                if not isinstance(parsed, dict):
                    raise ValueError("Top-level JSON is not an object")
                return parsed

        try:
            return retry_with_backoff(_do_req, retries=2, base_delay=2.5, label=f"Groq({model})")
        except Exception as exc:
            last_err = str(exc)
            logger.warning("Model %s failed; trying next fallback.", model)
    raise RuntimeError(f"Groq API call failed across all models: {last_err}")


def _trim_script_words(script: str, max_words: int = 215) -> str:
    clean = re.sub(r"[—–]+", ", ", script.strip())
    words = clean.split()
    if len(words) <= max_words:
        return clean
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    if len(sentences) <= 2:
        return " ".join(words[:max_words]).rstrip(",;:") + "."
    # Keep first hook sentence and final CTA sentence, trim middle if needed
    first, last = sentences[0], sentences[-1]
    middle = sentences[1:-1]
    while middle and len(f"{first} {' '.join(middle)} {last}".split()) > max_words:
        middle.pop()
    return f"{first} {' '.join(middle)} {last}".strip()


def generate_short_script(
    config: dict[str, Any],
    used_topics: list[str],
    analytics_feedback: str = "",
    trending_context: str = "",
) -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("API key secret (GEMINI_API_KEY) is missing.")

    preset_name = config.get("preset", "weird_stories")
    preset = config["presets"].get(preset_name) or next(iter(config["presets"].values()))
    niche_desc = config.get("custom_niche", "").strip() or preset["niche_prompt"]
    language = config.get("language", "English")
    avoid_block = "\n".join(f"- {t}" for t in used_topics[-80:]) if used_topics else "None yet."

    prompt = f"""Write ONE wildly entertaining, absurd, weird, useless-yet-completely-addictive short story for a USA/global English YouTube Short!

Niche & Vibe:
{niche_desc}

Language: {language}

{analytics_feedback}

Previously used stories (NEVER repeat):
{avoid_block}

MANDATORY STORYTELLING RULES:
1. NO FINANCE LECTURES! Write a bizarre, funny, escalating micro-story that makes the viewer laugh and stay until the final second (e.g., a town that accidentally elected a stubborn goat as mayor, a guy who built a secret nap fort behind his office vending machine, a man who tried to legally rent a single cloud, a cat that fired its own butler, a guy who ordered 4,000 rubber ducks at 2 AM).
2. 2-SECOND HOOK: Open right inside the absurd moment so nobody can scroll away. Never say "Hey guys" or "Today's story".
3. ESCALATION & TWIST: Every sentence adds a funnier, weirder twist with vivid places and objects (bedroom, forest, beach, courtroom, kitchen, space, desert road, etc.).
4. PUNCHY ENDING + CTA: End with a hilarious punchline + quick comment question + subscribe CTA (e.g., "Would you have voted for the goat? Comment YES or NO and subscribe for more weird stories!").
5. STRICT LENGTH: 160 to 200 spoken words ONLY (11 to 14 short, crisp sentences — designed for a gripping 65 to 85 second YouTube Short; NEVER use em-dashes, use commas or periods; no brackets, no emojis).
6. "description": 2 fun sentences + the comment question + 12 to 15 hashtags.
7. "tags": list of 12 to 15 YouTube keyword tags (no # symbol).

Return ONLY valid JSON with keys:
"topic", "title", "hook_headline", "script", "description", "tags"
"""

    if api_key.startswith("gsk_"):
        data = _call_groq(api_key, prompt)
    else:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=config.get("gemini_model", "gemini-2.5-flash"),
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.9),
        )
        data = _parse_json_lenient(response.text or "")

    for key in ["topic", "title", "hook_headline", "script", "description", "tags"]:
        if key not in data or not data[key]:
            raise ValueError(f"LLM response missing required field: {key}")

    data["script"] = _trim_script_words(str(data["script"]), max_words=215)
    data["sources"] = ["Original comedic micro-story"]

    # Dedicated AI Scene Director Manager analyzes EVERY sentence and builds exact matching scenes!
    logger.info("Handing script '%s' (%d words) to AI Scene Director Manager...", data["topic"], len(data["script"].split()))
    data["scenes"] = direct_scenes_for_script(data["script"], str(data["topic"]))

    desc = str(data["description"]).strip()
    existing_hashes = set(w.lower() for w in desc.split() if w.startswith("#"))
    extra_tags = [f"#{str(t).replace(' ', '').lstrip('#')}" for t in data.get("tags", [])]
    fallback_hashes = ["#Shorts", "#YouTubeShorts", "#WeirdStories", "#FunnyStories", "#Storytime", "#Animation"]
    to_add = [h for h in (extra_tags + fallback_hashes) if h.lower() not in existing_hashes]
    if len(existing_hashes) < 12 and to_add:
        desc = f"{desc}\n\n{' '.join(to_add[: 14 - len(existing_hashes)])}"
    data["description"] = desc

    if "#shorts" not in data["title"].lower():
        data["title"] = f"{data['title'][:66].strip()} #Shorts"
    return data
