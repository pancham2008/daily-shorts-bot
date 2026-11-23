"""Generate a tightly paced (95-118 words, 38-52s) Modern Marionette Paper-Cutout Storyboard & USA Short Script via Groq Free Tier."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

from src.math_verifier import verify_and_fix_scene_math
from src.utils import atomic_write_json, get_logger, retry_with_backoff, safe_read_json

logger = get_logger("script_gen")

VALID_SCENE_TYPES = [
    "hero_closeup",
    "golden_gate_open",
    "crowd_walking",
    "deal_vs_trap",
    "phone_checkout",
    "receipt_reveal",
    "gate_slam_trap",
    "puppet_fall_curse",
    "cta_finale",
]
VALID_SETTINGS = ["bank_street", "cafe", "mall", "airport", "tech_office"]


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
                            "content": "You are a viral USA animated storyteller directing a crisp 42-second modern paper-cutout marionette Short. Return ONLY one compact, valid JSON object with no markdown.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.75,
                    "max_tokens": 4096,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "daily-shorts-bot/7.1",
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


def _parse_items(raw_items: Any) -> list[list[str]]:
    parsed: list[list[str]] = []
    if not isinstance(raw_items, list):
        return parsed
    for it in raw_items[:3]:
        if isinstance(it, (list, tuple)) and len(it) >= 2:
            parsed.append([str(it[0]).strip(), str(it[1]).strip()])
        elif isinstance(it, str) and ":" in it:
            k, v = it.split(":", 1)
            parsed.append([k.strip(), v.strip()])
    return parsed


def normalize_scenes(raw_scenes: Any) -> list[dict[str, Any]]:
    """Validate modern marionette scenes: never repeat scene_type back-to-back, always end with cta_finale."""
    cleaned: list[dict[str, Any]] = []
    seq = raw_scenes if isinstance(raw_scenes, list) else []
    prev_type = None

    for idx, sc in enumerate(seq[:9]):
        obj = sc if isinstance(sc, dict) else {}
        st = str(obj.get("scene_type", "")).strip()
        if st not in VALID_SCENE_TYPES or st == prev_type or (idx < 8 and st == "cta_finale"):
            cands = [t for t in VALID_SCENE_TYPES if t != prev_type and t != "cta_finale"]
            st = cands[idx % len(cands)]
        prev_type = st

        setting = str(obj.get("setting", "bank_street")).strip()
        if setting not in VALID_SETTINGS:
            setting = "bank_street"

        items = _parse_items(obj.get("items", []))
        if st not in ("phone_checkout", "receipt_reveal"):
            items = []

        cleaned.append(
            {
                "scene_number": idx + 1,
                "scene_type": st,
                "setting": setting,
                "narration": str(obj.get("narration", "")).strip(),
                "items": items,
            }
        )

    defaults = [
        "hero_closeup",
        "golden_gate_open",
        "crowd_walking",
        "deal_vs_trap",
        "receipt_reveal",
        "phone_checkout",
        "gate_slam_trap",
        "puppet_fall_curse",
        "cta_finale",
    ]
    while len(cleaned) < 8:
        idx = len(cleaned)
        cleaned.append(
            {
                "scene_number": idx + 1,
                "scene_type": defaults[idx % len(defaults)],
                "setting": "bank_street",
                "narration": "",
                "items": [],
            }
        )

    cleaned[-1]["scene_type"] = "cta_finale"
    cleaned[-1]["items"] = []
    return cleaned


def _enforce_word_budget(scenes: list[dict[str, Any]], max_words: int = 122) -> list[dict[str, Any]]:
    """Ensure total spoken words stay under 122 (~48s max) so YouTube Shorts NEVER exceed 60 seconds."""
    total = sum(len(s.get("narration", "").split()) for s in scenes)
    if total <= max_words:
        return scenes

    logger.warning("Script too long (%d words > %d) — trimming verbose middle lines to stay under 55s.", total, max_words)
    # Trim second sentences from middle scenes (preserving Scene 1 hook and final CTA scene)
    for i in range(1, len(scenes) - 1):
        if total <= max_words:
            break
        narr = scenes[i].get("narration", "").strip()
        parts = re.split(r"(?<=[.!?])\s+", narr)
        if len(parts) > 1:
            kept = parts[0].strip()
            removed = len(narr.split()) - len(kept.split())
            scenes[i]["narration"] = kept
            total -= removed

    # If still over budget, trim per-scene word cap on middle scenes cleanly
    if total > max_words:
        for i in range(1, len(scenes) - 1):
            if total <= max_words:
                break
            words = scenes[i].get("narration", "").split()
            if len(words) > 14:
                trimmed = " ".join(words[:14]).rstrip(",;:") + "."
                total -= len(words) - 14
                scenes[i]["narration"] = trimmed

    return scenes


def generate_short_script(
    config: dict[str, Any],
    used_topics: list[str],
    analytics_feedback: str = "",
    trending_context: str = "",
) -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("API key secret (GEMINI_API_KEY) is missing.")

    preset_name = config.get("preset", "money_traps")
    preset = config["presets"].get(preset_name, config["presets"]["money_traps"])
    niche_desc = config.get("custom_niche", "").strip() or preset["niche_prompt"]
    language = config.get("language", "English")
    avoid_block = "\n".join(f"- {t}" for t in used_topics[-80:]) if used_topics else "None yet."

    prompt = f"""Write ONE viral USA-audience English YouTube Short told in a MODERN PAPER-CUTOUT MARIONETTE ANIMATION style (modern buildings, city streets, suits, coffee cups, smartphones, bank vaults).

Core Channel Niche:
{niche_desc}

Language: {language}

{analytics_feedback}

{trending_context}

Previously used topics (NEVER repeat):
{avoid_block}

MANDATORY RULES:
1. Build 8 sequential scenes in "scenes". Each scene's "narration" is ONLY 1 short, punchy sentence (11 to 15 words per scene). STRICT TOTAL WORD COUNT: 95 to 118 spoken words (MUST stay under 50 seconds!).
2. Internally brainstorm 5 different pattern-interrupt hooks, pick the SINGLE sharpest 2-second hook for Scene 1, and NEVER say "Hey guys" or "In this video".
3. Middle scenes expose the hidden pricing/tech/finance trap with clear US dollar figures ($ signs always included); clearly distinguish illustrative examples from verified reported fees.
4. Final scene MUST end with a punchy YES/NO comment question + Subscribe CTA.
5. Choose "scene_type" from: {", ".join(VALID_SCENE_TYPES)} (never repeat the same scene_type twice in a row; final scene MUST be "cta_finale").
6. Choose "setting" matching THIS topic: one of {", ".join(VALID_SETTINGS)}.
7. "items": ONLY for "receipt_reveal" or "phone_checkout", include 3 short strings like ["LATTE: $5.00", "CUP FEE: +$1.25", "TOTAL: $7.25"] matching THIS exact story; else [].
8. "sources": 1-2 short factual source strings.
9. "description": 2 punchy sentences + the comment question + 12 to 15 hashtags.
10. "tags": list of 12 to 15 YouTube keyword tags (no # symbol).

Return ONLY valid JSON with keys:
"topic", "title", "hook_headline", "sources", "description", "tags", "scenes"
Each item in "scenes" has keys: "scene_type", "setting", "narration", "items".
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
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.8),
        )
        data = _parse_json_lenient(response.text or "")

    for key in ["topic", "title", "hook_headline", "description", "tags", "scenes"]:
        if key not in data or not data[key]:
            raise ValueError(f"LLM response missing required field: {key}")

    scenes, math_warnings = verify_and_fix_scene_math(normalize_scenes(data.get("scenes")))
    for mw in math_warnings:
        logger.warning("MathVerifier: %s", mw)
    scenes = _enforce_word_budget(scenes, max_words=122)

    combined_script = " ".join(s["narration"] for s in scenes if s.get("narration")).strip() or str(data.get("script", "")).strip()
    if not combined_script:
        raise ValueError("No narration text found in scenes.")

    data["script"] = combined_script
    data["scenes"] = scenes
    logger.info("Generated Modern Marionette script '%s' (%d words, %d scenes)", data["topic"], len(combined_script.split()), len(scenes))

    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        sources = ["Consumer pricing & behavioral economics reference"]
    data["sources"] = [str(s).strip() for s in sources[:5]]

    desc = str(data["description"]).strip()
    existing_hashes = set(w.lower() for w in desc.split() if w.startswith("#"))
    extra_tags = [f"#{str(t).replace(' ', '').lstrip('#')}" for t in data.get("tags", [])]
    fallback_hashes = ["#Shorts", "#YouTubeShorts", "#MoneyPsychology", "#PricingTraps", "#SmartMoney", "#Animation"]
    to_add = [h for h in (extra_tags + fallback_hashes) if h.lower() not in existing_hashes]
    if len(existing_hashes) < 12 and to_add:
        desc = f"{desc}\n\n{' '.join(to_add[: 14 - len(existing_hashes)])}"
    data["description"] = desc

    if "#shorts" not in data["title"].lower():
        data["title"] = f"{data['title'][:66].strip()} #Shorts"
    return data
