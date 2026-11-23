"""Generate a word-to-word scene-matched USA YouTube Short script with concrete real-world HD video queries per scene."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

from src.utils import atomic_write_json, get_logger, retry_with_backoff, safe_read_json

logger = get_logger("script_gen")

VALID_OVERLAYS = ["none", "price_tag", "receipt_card", "cta_subscribe"]
VALID_CAMS = ["zoom_in", "zoom_out", "pan_right", "pan_left"]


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
                            "content": "You are a viral USA YouTube Shorts director. Return ONLY one compact, strictly valid JSON object with double quotes and no markdown.",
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
                    "User-Agent": "daily-shorts-bot/3.0",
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
    """Validate real-footage scenes, preserving exact narration, real video_query, and zero fake placeholder prices."""
    cleaned: list[dict[str, Any]] = []
    seq = raw_scenes if isinstance(raw_scenes, list) else []

    for idx, sc in enumerate(seq[:10]):
        obj = sc if isinstance(sc, dict) else {}
        narration = str(obj.get("narration", "")).strip()
        vq = str(obj.get("video_query", "")).strip() or "american city street walking"
        fq = str(obj.get("fallback_query", "")).strip() or "person lifestyle"
        overlay = str(obj.get("overlay_type", "none")).strip().lower()
        if overlay not in VALID_OVERLAYS:
            overlay = "none"
        cam = str(obj.get("camera", "")).strip()
        if cam not in VALID_CAMS:
            cam = VALID_CAMS[idx % len(VALID_CAMS)]
        items = _parse_items(obj.get("items", []))
        # Never show empty receipt/price cards
        if overlay in ("price_tag", "receipt_card") and len(items) < 2:
            overlay = "none"
            items = []

        cleaned.append(
            {
                "scene_number": idx + 1,
                "narration": narration,
                "video_query": vq,
                "fallback_query": fq,
                "overlay_type": overlay,
                "camera": cam,
                "items": items,
                "sfx_cue": "cash_ding" if overlay in ("price_tag", "receipt_card") else ("uplift_chime" if overlay == "cta_subscribe" else "whoosh"),
            }
        )

    if len(cleaned) < 6:
        defaults = [
            ("busy city street coffee shop exterior", "city street"),
            ("barista pouring latte coffee cup closeup", "coffee cup"),
            ("person looking shocked at receipt", "paper receipt"),
            ("customer paying credit card terminal", "credit card"),
            ("person checking smartphone banking app", "smartphone"),
            ("person smiling walking city street", "happy person"),
        ]
        while len(cleaned) < 6:
            idx = len(cleaned)
            vq, fq = defaults[idx]
            cleaned.append(
                {
                    "scene_number": idx + 1,
                    "narration": "",
                    "video_query": vq,
                    "fallback_query": fq,
                    "overlay_type": "cta_subscribe" if idx == 5 else "none",
                    "camera": VALID_CAMS[idx % len(VALID_CAMS)],
                    "items": [],
                    "sfx_cue": "uplift_chime" if idx == 5 else "whoosh",
                }
            )

    cleaned[-1]["overlay_type"] = "cta_subscribe"
    cleaned[-1]["items"] = []
    cleaned[-1]["sfx_cue"] = "uplift_chime"
    return cleaned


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

    prompt = f"""Write ONE viral USA-audience YouTube Short built from 8 to 10 REAL-WORLD HD VIDEO SCENES that match the narration WORD-FOR-WORD.

Core Channel Niche:
{niche_desc}

Language: {language}

{analytics_feedback}

{trending_context}

Previously used topics (NEVER repeat):
{avoid_block}

MANDATORY RULES:
1. Build the story as 8 to 10 sequential scenes in "scenes". Each scene's "narration" is 1-2 short, punchy spoken sentences (total across all scenes: 115 to 140 spoken words).
2. Scene 1 MUST be a shocking 2-second hook. Never say "Hey guys" or "In this video".
3. Middle scenes unpack the real-world consumer trap with concrete US dollar figures ($ signs always included) and vivid storytelling.
4. Final scene MUST end with a punchy YES/NO comment question + Subscribe CTA.
5. CRITICAL VISUAL MATCHING: For EVERY scene, write a concrete 3-5 word "video_query" for stock footage that LITERALLY shows what the narrator is saying in that exact sentence (real humans, real buildings, real roads, coffee cups, grocery aisles, airports, smartphones, receipts — NEVER abstract shapes!).
   - Example if talking about a $5 latte: Scene 1 video_query = "barista pouring latte coffee cup", Scene 2 = "coffee shop interior customers", Scene 3 = "customer looking shocked at receipt", Scene 4 = "busy city street cafe building".
   - Also provide a simple 2-word "fallback_query" (e.g. "coffee cup", "cafe counter", "city street").
6. "overlay_type": "none" for most scenes; use "receipt_card" or "price_tag" ONLY on 1-2 scenes where exact dollar math is spoken (and fill "items" with 2-3 strings like ["LATTE: $5.00", "UPGRADE: +$1.25", "TOTAL: $7.25"] matching THIS exact script!); final scene MUST be "cta_subscribe".
7. "sources": 1-2 short factual source strings.
8. "description": 2 punchy sentences + the comment question + 12 to 15 hashtags.
9. "tags": list of 12 to 15 YouTube keyword tags (no # symbol).

Return ONLY valid JSON with keys:
"topic", "title", "hook_headline", "sources", "description", "tags", "scenes"
Each item in "scenes" has keys: "narration", "video_query", "fallback_query", "overlay_type", "camera", "items".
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

    scenes = normalize_scenes(data.get("scenes"))
    # Assemble full narration strictly from the scenes so visuals & voiceover match word-for-word!
    combined_script = " ".join(s["narration"] for s in scenes if s.get("narration")).strip()
    if not combined_script:
        combined_script = str(data.get("script", "")).strip()
    if not combined_script:
        raise ValueError("No narration text found in scenes or script.")

    data["script"] = combined_script
    data["scenes"] = scenes
    logger.info("Generated real-footage script '%s' (%d words, %d scenes)", data["topic"], len(combined_script.split()), len(scenes))

    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        sources = ["Consumer pricing & behavioral economics reference"]
    data["sources"] = [str(s).strip() for s in sources[:5]]

    desc = str(data["description"]).strip()
    existing_hashes = set(w.lower() for w in desc.split() if w.startswith("#"))
    extra_tags = [f"#{str(t).replace(' ', '').lstrip('#')}" for t in data.get("tags", [])]
    fallback_hashes = ["#Shorts", "#YouTubeShorts", "#MoneyPsychology", "#PricingTraps", "#SmartMoney", "#ConsumerTips"]
    to_add = [h for h in (extra_tags + fallback_hashes) if h.lower() not in existing_hashes]
    if len(existing_hashes) < 12 and to_add:
        desc = f"{desc}\n\n{' '.join(to_add[: 14 - len(existing_hashes)])}"
    data["description"] = desc

    if "#shorts" not in data["title"].lower():
        data["title"] = f"{data['title'][:66].strip()} #Shorts"
    return data
