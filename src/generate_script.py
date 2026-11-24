"""Generate a gripping 60-90s Untold Documentary Short (Gemini Primary -> Groq Auto-Fallback) + Scene Director."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from src.llm_router import call_llm_json
from src.scene_director import direct_scenes_for_script
from src.utils import atomic_write_json, get_logger, safe_read_json

logger = get_logger("script_gen")


def load_used_topics(path: Path) -> list[str]:
    return list(safe_read_json(path, {"topics": []}).get("topics", []))


def save_used_topic(path: Path, topic: str) -> None:
    topics = load_used_topics(path)
    if topic and topic not in topics:
        topics.append(topic)
    atomic_write_json(path, {"topics": topics})


def _trim_script_words(script: str, max_words: int = 215) -> str:
    clean = re.sub(r"[—–]+", ", ", script.strip())
    words = clean.split()
    if len(words) <= max_words:
        return clean
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    if len(sentences) <= 2:
        return " ".join(words[:max_words]).rstrip(",;:") + "."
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
    if not (os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GROQ_API_KEY", "").strip()):
        raise RuntimeError("Both GEMINI_API_KEY and GROQ_API_KEY are missing.")

    preset_name = config.get("preset", "untold_docs")
    preset = config["presets"].get(preset_name) or next(iter(config["presets"].values()))
    niche_desc = config.get("custom_niche", "").strip() or preset["niche_prompt"]
    language = config.get("language", "English")
    avoid_block = "\n".join(f"- {t}" for t in used_topics[-80:]) if used_topics else "None yet."
    trend_block = f"\n{trending_context}\n" if trending_context.strip() else ""

    prompt = f"""Write ONE jaw-dropping, cinematic 60-90 second USA/Global YouTube Short mini-documentary script!

Channel Niche & 5 Dominating Pillars:
{niche_desc}

Language: {language}

{analytics_feedback}
{trend_block}
Previously covered topics (NEVER repeat):
{avoid_block}

MANDATORY CINEMA STORYTELLING RULES:
1. INSTANT 2-SECOND VISCERAL HOOK with exact clock time, date, number, or life-or-death stake. NEVER say "Hey guys", "Welcome back", or "Imagine".
2. HYPER-SPECIFIC REAL DOCUMENTED FACTS: weave in exact year/date, city/facility, real names/roles, and exact physical mechanism.
3. NON-STOP ESCALATING TENSION & TWIST every 2 sentences.
4. ENGAGING COMMENT-BAIT ENDING + SUBSCRIBE CTA: End with a fresh, thought-provoking question about THIS exact story that forces viewers to comment their opinion + subscribe (e.g., "Would you have trusted your gut or taken the risk? Tell me in the comments and subscribe for more untold true stories." — vary the wording every video, lowercase natural speech, NO ALL-CAPS YES/NO).
5. STRICT LENGTH: 165-198 spoken words ONLY. NO em-dashes (—), en-dashes (–), semicolons, brackets, or emojis.
6. "description": 2 gripping sentences + comment question + 12-15 hashtags.
7. "tags": 12-15 high-search YouTube keyword tags (no #).
8. "location_stamp": 2-4 word stamp (e.g. "BOSTON • 1990").
9. "hook_headline": max 7 words matching this exact story.

Return ONLY valid JSON with keys:
"topic", "title", "hook_headline", "location_stamp", "script", "description", "tags"
"""

    data = call_llm_json(
        system_prompt="You are an elite Netflix-style mini-documentary writer for YouTube Shorts. Return ONLY valid JSON.",
        user_prompt=prompt,
        temperature=0.8,
        max_tokens=4500,
        tag="PanchamDocsScript",
    )

    for key in ["topic", "title", "hook_headline", "script", "description", "tags"]:
        if key not in data or not data[key]:
            raise ValueError(f"LLM response missing required field: {key}")

    data["script"] = _trim_script_words(str(data["script"]), max_words=215)
    data["sources"] = ["Documented historical / engineering / psychology case study"]
    data["location_stamp"] = str(data.get("location_stamp", "")).strip()[:28]
    data["scenes"] = direct_scenes_for_script(data["script"], str(data["topic"]))

    desc = str(data["description"]).strip()
    existing_hashes = set(w.lower() for w in desc.split() if w.startswith("#"))
    extra_tags = [f"#{str(t).replace(' ', '').lstrip('#')}" for t in data.get("tags", [])]
    fallback_hashes = ["#Shorts", "#YouTubeShorts", "#UntoldStories", "#TrueStory", "#Documentary", "#PanchamDocs"]
    to_add = [h for h in (extra_tags + fallback_hashes) if h.lower() not in existing_hashes]
    if len(existing_hashes) < 12 and to_add:
        desc = f"{desc}\n\n{' '.join(to_add[: 14 - len(existing_hashes)])}"
    data["description"] = desc
    if "#shorts" not in data["title"].lower():
        data["title"] = f"{data['title'][:66].strip()} #Shorts"
    return data
