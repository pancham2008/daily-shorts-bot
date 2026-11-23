"""Generate a viral USA V10 Cinema 3D Short script with dramatic micro-pauses, diverse 3D visuals, and 3D Subscribe CTA finale."""

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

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


def _extract_json_text(raw: str) -> str:
    txt = raw.strip()
    if "```" in txt:
        for part in txt.split("```"):
            s = part.strip()
            if s.startswith("json"):
                s = s[4:].strip()
            if s.startswith("{") and s.endswith("}"):
                return s
    start, end = txt.find("{"), txt.rfind("}")
    return txt[start : end + 1] if start != -1 and end > start else txt


def _call_groq(api_key: str, prompt: str) -> str:
    models = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
    last_err = None
    for model in models:
        payload = json.dumps(
            {
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a viral USA YouTube Shorts storyteller. Return ONLY one valid JSON object.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.9,
                "max_tokens": 2400,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "daily-shorts-bot/10.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                extracted = _extract_json_text(body["choices"][0]["message"]["content"])
                json.loads(extracted)
                return extracted
        except urllib.error.HTTPError as exc:
            last_err = f"{exc} ({exc.read().decode('utf-8', errors='ignore')[:250]})"
        except Exception as exc:
            last_err = str(exc)
    raise RuntimeError(f"Groq API call failed: {last_err}")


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

    prompt = f"""Write ONE viral USA-audience 3D animated YouTube Short script and 10-scene cinematic storyboard.

Core Channel Niche:
{niche_desc}

Language: {language}

{analytics_feedback}

{trending_context}

Previously used topics (NEVER repeat):
{avoid_block}

MANDATORY VIRAL STRUCTURE:
1. SHOCKING 2-SECOND HOOK (0-3s): Open with something genuinely shocking so the viewer thinks "WAIT, WHAT?!" and CANNOT scroll away. Never say "Hey guys" or "In this video".
2. THE TWIST & NUMBERS (3-24s): Unpack the hidden trick with concrete US dollar numbers (always include $ signs like $299, +$149) and vivid storytelling. Use "..." once or twice right before the biggest twist for natural dramatic TTS pacing.
3. THE POWER TAKEAWAY (24-36s): Give ONE crisp, unforgettable rule to outsmart it.
4. SPOKEN COMMENT-BAIT QUESTION + SUBSCRIBE CTA (last 6-8 seconds — MUST BE SPOKEN IN THE SCRIPT):
   End naturally with a punchy YES/NO comment question + subscribe CTA (e.g., "Would you pay this hidden fee? Comment YES or NO below... and hit subscribe so you never get tricked again!").
5. Total length: 115 to 140 spoken words ONLY (pure narration text ready for TTS — no brackets, no emojis, no markdown).
6. SEO & Hashtags:
   - "description": 2 punchy sentences + the comment question + 12 to 15 highly relevant topic-specific & niche hashtags.
   - "tags": list of 12 to 15 high-search YouTube keyword tags (no # symbol).
7. Provide EXACTLY 10 scenes matching the story beats:
   - "visual": pick from {", ".join(VALID_VISUALS)}.
     * Use "dynamic_bars" AT MOST ONCE (ONLY for numeric dollar comparisons).
     * Use "contract_stamp" for fine print/terms, "digital_lock" for lock-in/paywalls, "year_stack" for multi-year cost growth, "phone_trap" for app/checkout UI.
     * Scene 10 (the final scene) MUST ALWAYS be "cta_finale".
     * NEVER repeat the same "visual" twice in a row.
   - "env": one of {", ".join(VALID_ENVS)}
   - "camera": one of {", ".join(VALID_CAMS)}
   - "items": For "dynamic_bars", "fee_receipt", "contract_stamp", or "phone_trap", provide 3 short strings like ["LISTED: $19", "FEE: +$11", "TOTAL: $30"] matching THIS exact topic (always include $ for money!); else [].

Return ONLY valid JSON with keys:
"topic", "title", "hook_headline", "script", "description", "tags", "scenes"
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
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.9),
        )
        raw_text = _extract_json_text(response.text or "")

    data = json.loads(raw_text)
    for key in ["topic", "title", "hook_headline", "script", "description", "tags"]:
        if key not in data or not data[key]:
            raise ValueError(f"LLM response missing required field: {key}")

    desc = str(data["description"]).strip()
    existing_hashes = set(w.lower() for w in desc.split() if w.startswith("#"))
    extra_tags = [f"#{str(t).replace(' ', '').lstrip('#')}" for t in data.get("tags", [])]
    fallback_hashes = ["#Shorts", "#YouTubeShorts", "#MoneyPsychology", "#PricingTraps", "#SmartMoney", "#3DAnimation"]
    to_add = [h for h in (extra_tags + fallback_hashes) if h.lower() not in existing_hashes]
    if len(existing_hashes) < 12 and to_add:
        desc = f"{desc}\n\n{' '.join(to_add[: 14 - len(existing_hashes)])}"
    data["description"] = desc

    raw_scenes = data.get("scenes") or []
    cleaned: list[dict[str, Any]] = []
    prev_vis = None
    bars_used = False
    for idx, sc in enumerate(raw_scenes[:10]):
        vis = sc.get("visual", "") if isinstance(sc, dict) else ""
        env = sc.get("env", "") if isinstance(sc, dict) else ""
        cam = sc.get("camera", "") if isinstance(sc, dict) else ""
        items = _parse_items(sc.get("items", []) if isinstance(sc, dict) else [])

        # Prevent repeated dynamic_bars in the same Short
        if vis == "dynamic_bars":
            if bars_used:
                vis = "year_stack" if prev_vis != "year_stack" else "fee_receipt"
            else:
                bars_used = True

        if vis not in VALID_VISUALS or vis == prev_vis or (idx < 9 and vis == "cta_finale"):
            cands = [v for v in VALID_VISUALS if v != prev_vis and v != "cta_finale" and (v != "dynamic_bars" or not bars_used)]
            vis = cands[idx % len(cands)]
        prev_vis = vis
        if env not in VALID_ENVS:
            env = VALID_ENVS[idx % len(VALID_ENVS)]
        if cam not in VALID_CAMS:
            cam = VALID_CAMS[idx % len(VALID_CAMS)]
        cleaned.append({"visual": vis, "env": env, "camera": cam, "items": items})

    if len(cleaned) < 6:
        cleaned = [
            {"visual": "puppet_hook", "env": "store", "camera": "zoom_in", "items": []},
            {"visual": "phone_trap", "env": "apartment", "camera": "zoom_in", "items": [["DEAL", "$19"], ["AUTO-RENEW", "ON"], ["HIDDEN FEE", "+$11"]]},
            {"visual": "contract_stamp", "env": "city_night", "camera": "pan_right", "items": [["CLAUSE 14", "AUTO-BILL"], ["CANCEL FEE", "$99"], ["LOCK-IN", "12 MO"]]},
            {"visual": "dynamic_bars", "env": "store", "camera": "zoom_in", "items": [["LISTED", "$19"], ["FEE", "+$11"], ["TOTAL", "$30"]]},
            {"visual": "money_drain", "env": "apartment", "camera": "pan_left", "items": []},
            {"visual": "digital_lock", "env": "city_night", "camera": "zoom_in", "items": []},
            {"visual": "year_stack", "env": "store", "camera": "zoom_out", "items": []},
            {"visual": "hero_shield", "env": "apartment", "camera": "zoom_out", "items": []},
            {"visual": "cta_finale", "env": "city_night", "camera": "zoom_in", "items": []},
        ]
    else:
        # Always enforce final scene = 3D Subscribe CTA Finale
        cleaned[-1]["visual"] = "cta_finale"
        cleaned[-1]["items"] = []

    data["scenes"] = cleaned

    if "#shorts" not in data["title"].lower():
        data["title"] = f"{data['title'][:66].strip()} #Shorts"
    return data
