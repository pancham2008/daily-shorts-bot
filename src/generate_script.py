"""Generate a fast-paced 10-scene 2D animated YouTube Short script with topic-specific visual data."""

import json
import os
import urllib.request
from pathlib import Path
from typing import Any

VALID_VISUALS = [
    "puppet_hook",
    "dynamic_bars",
    "fee_receipt",
    "real_brain",
    "money_drain",
    "alarm_clock",
    "phone_trap",
    "hero_shield",
]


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
                    {
                        "role": "system",
                        "content": "You are a viral YouTube Shorts retention writer. Always reply with strictly valid JSON.",
                    },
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
                "User-Agent": "daily-shorts-bot/3.0",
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

    preset_name = config.get("preset", "money_traps")
    preset = config["presets"].get(preset_name, config["presets"]["money_traps"])
    niche_desc = config.get("custom_niche", "").strip() or preset["niche_prompt"]
    language = config.get("language", "English")

    recent_topics = used_topics[-60:]
    avoid_block = "\n".join(f"- {t}" for t in recent_topics) if recent_topics else "None yet."

    prompt = f"""Create ONE high-retention 2D animated YouTube Short concept, voiceover script, and 10 fast-paced visual beats.

Niche & Style:
{niche_desc}

Language: {language}

Previously used topics (DO NOT repeat any of these):
{avoid_block}

Rules:
1. First sentence MUST be a 2-second curiosity hook (no "Hey guys", no "Welcome").
2. Spoken script must be pure narration text ready for TTS (no stage directions, no brackets, no emojis, no markdown).
3. Keep it tight: 115 to 140 spoken words (35 to 45 seconds total).
4. Title under 75 characters, ending with #Shorts.
5. Provide EXACTLY 10 scenes in chronological order matching the script. NEVER repeat the same "visual" twice in a row.
   Choose "visual" strictly from: {", ".join(VALID_VISUALS)}.
   Each scene object must have:
   - "visual": one of the allowed names above
   - "callout": punchy 2-3 word uppercase badge specific to THAT beat (e.g., "+30% HIDDEN FEE", "LOSS BIAS", "CHECK BREAKDOWN")
   - "items": ONLY for "dynamic_bars" or "fee_receipt" — list of 3 short [label, value] pairs matching THIS EXACT topic (e.g., [["BASE", "$199"], ["FEE", "+$55"], ["TOTAL", "$254"]]). For other visuals pass [].

Return strictly valid JSON with keys:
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
        raw_text = (response.text or "").strip()

    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`").replace("json\n", "", 1).strip()

    data = json.loads(raw_text)
    for key in ["topic", "title", "hook_headline", "script", "description", "tags"]:
        if key not in data or not data[key]:
            raise ValueError(f"LLM response missing required field: {key}")

    raw_scenes = data.get("scenes") or []
    cleaned: list[dict[str, Any]] = []
    prev_vis = None
    for idx, sc in enumerate(raw_scenes[:10]):
        vis = sc.get("visual", "") if isinstance(sc, dict) else ""
        callout = sc.get("callout", "") if isinstance(sc, dict) else ""
        items = sc.get("items", []) if isinstance(sc, dict) else []
        if vis not in VALID_VISUALS or vis == prev_vis:
            candidates = [v for v in VALID_VISUALS if v != prev_vis]
            vis = candidates[idx % len(candidates)]
        prev_vis = vis
        cleaned.append(
            {
                "visual": vis,
                "callout": str(callout or f"STEP {idx + 1}").upper()[:22],
                "items": items if isinstance(items, list) else [],
            }
        )

    if len(cleaned) < 6:
        cleaned = [
            {"visual": "puppet_hook", "callout": "WAIT A SECOND", "items": []},
            {"visual": "fee_receipt", "callout": "HIDDEN CHARGE", "items": [["BASE", "$100"], ["FEE", "+$28"], ["TOTAL", "$128"]]},
            {"visual": "real_brain", "callout": "BRAIN BIAS", "items": []},
            {"visual": "money_drain", "callout": "SILENT DRAIN", "items": []},
            {"visual": "alarm_clock", "callout": "FAKE URGENCY", "items": []},
            {"visual": "phone_trap", "callout": "FINE PRINT", "items": []},
            {"visual": "dynamic_bars", "callout": "REAL COST", "items": [["LISTED", "$100"], ["EXTRA", "+$28"], ["PAID", "$128"]]},
            {"visual": "hero_shield", "callout": "BEAT THE TRAP", "items": []},
        ]
    data["scenes"] = cleaned

    if "#shorts" not in data["title"].lower():
        data["title"] = f"{data['title'][:66].strip()} #Shorts"
    return data
