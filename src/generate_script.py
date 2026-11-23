"""Generate a source-grounded USA 3D Short script + rich 10-scene storyboard using Groq Free Tier with JSON repair & retries."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from src.utils import atomic_write_json, get_logger, retry_with_backoff, safe_read_json

logger = get_logger("script_gen")

VALID_VISUALS = [
    "puppet_hook",
    "phone_trap",
    "fee_receipt",
    "contract_stamp",
    "dynamic_bars",
    "money_drain",
    "digital_lock",
    "year_stack",
    "real_brain",
    "alarm_clock",
    "hero_shield",
    "cta_finale",
]
VALID_ENVS = ["apartment", "store", "city_night"]
VALID_CAMS = ["zoom_in", "pan_right", "pan_left", "zoom_out"]

DEFAULT_SFX_BY_VISUAL = {
    "puppet_hook": "ui_pop",
    "phone_trap": "alert_ping",
    "fee_receipt": "cash_ding",
    "contract_stamp": "stamp_thud",
    "dynamic_bars": "cash_ding",
    "money_drain": "cash_ding",
    "digital_lock": "stamp_thud",
    "year_stack": "cash_ding",
    "real_brain": "whoosh_pulse",
    "alarm_clock": "alert_ping",
    "hero_shield": "uplift_chime",
    "cta_finale": "uplift_chime",
}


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
    """Parse JSON from LLM output with automatic repair for trailing commas and control characters."""
    extracted = _extract_json_text(raw)
    if not extracted:
        raise ValueError("Empty LLM content")
    # Clean trailing commas before } or ]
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
                            "content": "You are a viral USA YouTube Shorts storyteller. Output ONLY one compact, strictly valid JSON object with double quotes and no markdown.",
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
                    "User-Agent": "daily-shorts-bot/2.1",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                msg = body["choices"][0]["message"]
                content = msg.get("content") or ""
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
    """Validate and enrich the 10-scene storyboard with full director metadata and zero duplicate bar charts."""
    cleaned: list[dict[str, Any]] = []
    prev_vis = None
    bars_used = False
    seq = raw_scenes if isinstance(raw_scenes, list) else []

    for idx, sc in enumerate(seq[:10]):
        obj = sc if isinstance(sc, dict) else {}
        vis = str(obj.get("visual", "")).strip()
        env = str(obj.get("env", "")).strip()
        cam = str(obj.get("camera", "")).strip()
        items = _parse_items(obj.get("items", []))

        if vis == "dynamic_bars":
            if bars_used:
                vis = "year_stack" if prev_vis != "year_stack" else "fee_receipt"
            else:
                bars_used = True

        if vis not in VALID_VISUALS or vis == prev_vis or (idx < 9 and vis == "cta_finale"):
            cands = [
                v
                for v in VALID_VISUALS
                if v != prev_vis and v != "cta_finale" and (v != "dynamic_bars" or not bars_used)
            ]
            vis = cands[idx % len(cands)]
        prev_vis = vis

        if env not in VALID_ENVS:
            env = VALID_ENVS[idx % len(VALID_ENVS)]
        if cam not in VALID_CAMS:
            cam = VALID_CAMS[idx % len(VALID_CAMS)]

        cleaned.append(
            {
                "scene_number": idx + 1,
                "visual": vis,
                "env": env,
                "camera": cam,
                "items": items,
                "narration": str(obj.get("narration", "")).strip(),
                "visual_description": str(obj.get("visual_description", f"3D {vis.replace('_', ' ')} in {env}")).strip(),
                "lighting": str(obj.get("lighting", "3-point studio + cyan/gold rim")).strip(),
                "motion_graphics": str(obj.get("motion_graphics", "spring entrance + karaoke captions")).strip(),
                "bgm_cue": str(obj.get("bgm_cue", "twist_drop" if idx == 2 else "ducked_bed")).strip(),
                "sfx_cue": str(obj.get("sfx_cue", DEFAULT_SFX_BY_VISUAL.get(vis, "whoosh"))).strip(),
                "transition": str(obj.get("transition", "whip_whoosh" if idx > 0 else "hard_hook")).strip(),
            }
        )

    if len(cleaned) < 10:
        fallback_templates = [
            ("puppet_hook", "store", "zoom_in", []),
            ("phone_trap", "apartment", "zoom_in", [["DEAL", "$19"], ["AUTO-RENEW", "ON"], ["HIDDEN FEE", "+$11"]]),
            ("contract_stamp", "city_night", "pan_right", [["CLAUSE 14", "AUTO-BILL"], ["CANCEL FEE", "$99"], ["LOCK-IN", "12 MO"]]),
            ("dynamic_bars", "store", "zoom_in", [["LISTED", "$19"], ["FEE", "+$11"], ["TOTAL", "$30"]]),
            ("money_drain", "apartment", "pan_left", []),
            ("digital_lock", "city_night", "zoom_in", []),
            ("year_stack", "store", "zoom_out", []),
            ("real_brain", "city_night", "pan_right", []),
            ("hero_shield", "apartment", "zoom_out", []),
            ("cta_finale", "city_night", "zoom_in", []),
        ]
        while len(cleaned) < 10:
            idx = len(cleaned)
            vis, env, cam, items = fallback_templates[idx]
            if vis == "dynamic_bars" and bars_used:
                vis, items = "fee_receipt", []
            elif vis == "dynamic_bars":
                bars_used = True
            cleaned.append(
                {
                    "scene_number": idx + 1,
                    "visual": vis,
                    "env": env,
                    "camera": cam,
                    "items": items,
                    "narration": "",
                    "visual_description": f"3D {vis.replace('_', ' ')} scene",
                    "lighting": "3-point studio + cyan/gold rim",
                    "motion_graphics": "spring pop + karaoke captions",
                    "bgm_cue": "twist_drop" if idx == 2 else "ducked_bed",
                    "sfx_cue": DEFAULT_SFX_BY_VISUAL.get(vis, "whoosh"),
                    "transition": "whip_whoosh" if idx > 0 else "hard_hook",
                }
            )

    cleaned[-1]["visual"] = "cta_finale"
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

    prompt = f"""Write ONE viral USA-audience 3D animated YouTube Short script and 10-scene storyboard.

Core Channel Niche:
{niche_desc}

Language: {language}

{analytics_feedback}

{trending_context}

Previously used topics (NEVER repeat):
{avoid_block}

MANDATORY RULES:
1. SHOCKING 2-SECOND HOOK (0-3s): Grab attention immediately with a relatable American consumer moment. Never say "Hey guys" or "In this video".
2. THE TWIST & VERIFIED NUMBERS (3-24s): Unpack the hidden pricing or tech trap with clear US dollar figures (always include $ signs). Use "..." once or twice before the twist for dramatic pacing. Never invent fake studies or unsupported allegations.
3. THE POWER TAKEAWAY (24-36s): Give ONE practical consumer rule to avoid the trap.
4. SPOKEN YES/NO COMMENT QUESTION + SUBSCRIBE CTA (last 6-8 seconds — MUST BE SPOKEN IN THE SCRIPT).
5. Total length: 115 to 140 spoken words ONLY (pure narration text ready for TTS — no brackets, no emojis, no markdown, no unescaped double quotes inside text).
6. "sources": 1-2 short factual source strings (publisher name from headlines above or FTC/CFPB).
7. "description": 2 punchy sentences + the comment question + 12 to 15 hashtags.
8. "tags": list of 12 to 15 YouTube keyword tags (no # symbol).
9. "scenes": EXACTLY 10 compact objects, each with ONLY these 4 keys:
   - "visual": one of {", ".join(VALID_VISUALS)} (use "dynamic_bars" AT MOST ONCE; Scene 10 MUST be "cta_finale"; never repeat the same visual twice in a row)
   - "env": one of {", ".join(VALID_ENVS)}
   - "camera": one of {", ".join(VALID_CAMS)}
   - "items": ONLY for "dynamic_bars", "fee_receipt", "contract_stamp", or "phone_trap" — 3 short strings like ["LISTED: $19", "FEE: +$11", "TOTAL: $30"]; else [].

Return ONLY valid JSON with keys:
"topic", "title", "hook_headline", "script", "sources", "description", "tags", "scenes"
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

    for key in ["topic", "title", "hook_headline", "script", "description", "tags"]:
        if key not in data or not data[key]:
            raise ValueError(f"LLM response missing required field: {key}")

    word_count = len(str(data["script"]).split())
    logger.info("Generated script '%s' (%d spoken words)", data["topic"], word_count)

    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        sources = ["Consumer pricing & behavioral economics reference"]
    data["sources"] = [str(s).strip() for s in sources[:5]]

    desc = str(data["description"]).strip()
    existing_hashes = set(w.lower() for w in desc.split() if w.startswith("#"))
    extra_tags = [f"#{str(t).replace(' ', '').lstrip('#')}" for t in data.get("tags", [])]
    fallback_hashes = ["#Shorts", "#YouTubeShorts", "#MoneyPsychology", "#PricingTraps", "#SmartMoney", "#3DAnimation"]
    to_add = [h for h in (extra_tags + fallback_hashes) if h.lower() not in existing_hashes]
    if len(existing_hashes) < 12 and to_add:
        desc = f"{desc}\n\n{' '.join(to_add[: 14 - len(existing_hashes)])}"
    data["description"] = desc

    data["scenes"] = normalize_scenes(data.get("scenes"))

    if "#shorts" not in data["title"].lower():
        data["title"] = f"{data['title'][:66].strip()} #Shorts"
    return data
