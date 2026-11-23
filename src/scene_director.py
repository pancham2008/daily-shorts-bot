"""AI Scene Director Manager: analyzes a script sentence-by-sentence and assigns exact matching environments, characters & props (no irrelevant buildings/suits/cars)."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any

from src.utils import get_logger, retry_with_backoff

logger = get_logger("scene_director")

VALID_ENVIRONMENTS = [
    "cozy_room",
    "city_street",
    "forest_night",
    "ocean_beach",
    "courtroom",
    "kitchen_diner",
    "outer_space",
    "office_desk",
    "desert_road",
    "stage_spotlight",
]

VALID_CHARACTERS = [
    "everyday_person",
    "eccentric_hero",
    "judge_boss",
    "cat_sidekick",
    "duck_sidekick",
    "goat_sidekick",
    "none",
]

VALID_POSES = [
    "idle",
    "walk",
    "point",
    "shock",
    "laugh",
    "sneak",
    "celebrate",
    "falling",
]

VALID_PROPS = [
    "none",
    "coffee_mug",
    "smartphone",
    "letter_scroll",
    "mystery_box",
    "trophy_crown",
    "alarm_clock",
    "floating_cloud",
    "magnifying_glass",
    "megaphone",
    "rubber_duck",
    "pizza_slice",
]


def _extract_json_array_or_obj(raw: str) -> Any:
    txt = (raw or "").strip()
    if "```" in txt:
        for part in txt.split("```"):
            s = part.strip()
            if s.startswith("json"):
                s = s[4:].strip()
            if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
                txt = s
                break
    s_obj, e_obj = txt.find("{"), txt.rfind("}")
    if s_obj != -1 and e_obj > s_obj:
        cleaned = re.sub(r",\s*([}\]])", r"\1", txt[s_obj : e_obj + 1])
        return json.loads(cleaned, strict=False)
    raise ValueError("No valid JSON object returned by Scene Director")


def _split_into_sentences(script_text: str) -> list[str]:
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script_text.strip()) if s.strip()]
    # Merge tiny fragments so we get 7-10 clean visual beats
    merged: list[str] = []
    for p in parts:
        if merged and len(merged[-1].split()) < 6:
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    return merged[:10] if merged else [script_text.strip()]


def _heuristic_scene_for_sentence(sentence: str, idx: int, total: int) -> dict[str, Any]:
    """Smart offline fallback that matches keywords to environments/props without forcing buildings/cars."""
    s = sentence.lower()
    env = "stage_spotlight"
    if any(k in s for k in ("courtroom", "court", "judge", "law", "mayor", "police", "town", "council", "arrest", "sue")):
        env = "courtroom"
    elif any(k in s for k in ("bedroom", "living room", "couch", "home", "house", "apartment", "nap", "sleep")):
        env = "cozy_room"
    elif any(k in s for k in ("forest", "tree", "woods", "park", "mountain", "camping", "squirrel", "bear")):
        env = "forest_night"
    elif any(k in s for k in ("beach", "ocean", "sea", "boat", "island", "swim", "water", "duck")):
        env = "ocean_beach"
    elif any(k in s for k in ("kitchen", "cafe", "coffee", "pizza", "restaurant", "diner", "fridge", "cook", "eat")):
        env = "kitchen_diner"
    elif any(k in s for k in ("space", "moon", "alien", "rocket", "planet", "star", "cloud", "sky")):
        env = "outer_space"
    elif any(k in s for k in ("office", "boss", "desk", "work", "meeting", "email", "laptop", "job")):
        env = "office_desk"
    elif any(k in s for k in ("desert", "highway", "road", "drive", "car", "bus", "middle of nowhere")):
        env = "desert_road"
    elif any(k in s for k in ("street", "city", "store", "shop", "neighbor", "mall")):
        env = "city_street"

    char = "everyday_person"
    if any(k in s for k in ("cat", "kitten")):
        char = "cat_sidekick"
    elif any(k in s for k in ("duck", "bird")):
        char = "duck_sidekick"
    elif any(k in s for k in ("goat", "sheep", "cow")):
        char = "goat_sidekick"
    elif any(k in s for k in ("judge", "boss", "mayor", "official", "ceo")):
        char = "judge_boss"
    elif idx == 0:
        char = "eccentric_hero"

    prop = "none"
    if "coffee" in s or "tea" in s:
        prop = "coffee_mug"
    elif "phone" in s or "app" in s or "text" in s:
        prop = "smartphone"
    elif any(k in s for k in ("letter", "rule", "law", "contract", "sign", "note")):
        prop = "letter_scroll"
    elif any(k in s for k in ("box", "package", "delivery", "mystery")):
        prop = "mystery_box"
    elif any(k in s for k in ("won", "mayor", "king", "crown", "trophy", "award", "hero")):
        prop = "trophy_crown"
    elif any(k in s for k in ("morning", "clock", "minute", "hour", "time", "alarm")):
        prop = "alarm_clock"
    elif "cloud" in s or "sky" in s:
        prop = "floating_cloud"
    elif "duck" in s:
        prop = "rubber_duck"
    elif "pizza" in s or "food" in s:
        prop = "pizza_slice"
    elif any(k in s for k in ("secret", "found", "inspect", "clue")):
        prop = "magnifying_glass"

    pose = "idle"
    if idx == total - 1:
        pose = "celebrate"
    elif any(k in s for k in ("shock", "wait", "what", "accidentally", "suddenly", "panicked", "crazy")):
        pose = "shock"
    elif any(k in s for k in ("walk", "ran", "marched", "went")):
        pose = "walk"
    elif any(k in s for k in ("laugh", "funny", "hilarious", "joke")):
        pose = "laugh"
    elif any(k in s for k in ("secret", "quietly", "snuck", "hid")):
        pose = "sneak"
    elif any(k in s for k in ("fell", "dropped", "crashed")):
        pose = "falling"
    elif idx == 0:
        pose = "point"

    return {
        "scene_number": idx + 1,
        "narration": sentence,
        "environment": env,
        "character": char,
        "secondary_character": "none",
        "pose": pose,
        "prop": prop,
        "is_cta": idx == total - 1,
        "banner_text": "",
    }


def direct_scenes_for_script(script_text: str, topic: str) -> list[dict[str, Any]]:
    """Dedicated AI Scene Director Manager: maps every sentence to its exact matching visual world, character & prop."""
    sentences = _split_into_sentences(script_text)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if not api_key.startswith("gsk_"):
        return [_heuristic_scene_for_sentence(s, i, len(sentences)) for i, s in enumerate(sentences)]

    numbered = "\n".join(f"{i+1}. {s}" for i, s in enumerate(sentences))
    prompt = f"""You are the dedicated Visual Scene Director Manager for a vintage paper-cutout animated Short.
Your ONLY job is to read each sentence of this story and pick the EXACT matching environment, character, pose, and prop.
NEVER add city buildings, suits, or cars unless that specific sentence actually takes place in a city or office!

TOPIC: {topic}
SENTENCES:
{numbered}

ALLOWED VALUES ONLY:
- "environment": one of {", ".join(VALID_ENVIRONMENTS)}
- "character": one of {", ".join(VALID_CHARACTERS)}
- "secondary_character": one of {", ".join(VALID_CHARACTERS)} (use "none" unless 2 characters interact)
- "pose": one of {", ".join(VALID_POSES)}
- "prop": one of {", ".join(VALID_PROPS)} (ONLY pick a prop if it actually fits the sentence; otherwise "none")
- "banner_text": optional 2-3 word comedic label ONLY when a sign/headline helps (e.g. "MAYOR GOAT", "4,000 DUCKS"), else ""

Return ONLY valid JSON:
{{"scenes": [{{"index": 1, "environment": "...", "character": "...", "secondary_character": "none", "pose": "...", "prop": "...", "banner_text": ""}}, ...]}}
Include EXACTLY {len(sentences)} items matching sentences 1 to {len(sentences)}.
"""

    directed: list[dict[str, Any]] | None = None
    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.1-8b-instant"):
        def _req() -> list[dict[str, Any]]:
            payload = json.dumps(
                {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": "Return ONLY valid JSON matching the requested schema."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.4,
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
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
                parsed = _extract_json_array_or_obj(raw)
                items = parsed.get("scenes") if isinstance(parsed, dict) else parsed
                if not isinstance(items, list) or not items:
                    raise ValueError("Empty scenes from Scene Director")
                return items

        try:
            directed = retry_with_backoff(_req, retries=2, base_delay=2.0, label=f"SceneDirector({model})")
            logger.info("Scene Director mapped %d sentence-accurate scenes via %s", len(sentences), model)
            break
        except Exception as exc:
            logger.warning("Scene Director model %s failed (%s); trying fallback.", model, exc)

    final_scenes: list[dict[str, Any]] = []
    for idx, sent in enumerate(sentences):
        base = _heuristic_scene_for_sentence(sent, idx, len(sentences))
        if directed and idx < len(directed) and isinstance(directed[idx], dict):
            d = directed[idx]
            env = str(d.get("environment", "")).strip()
            char = str(d.get("character", "")).strip()
            sec = str(d.get("secondary_character", "none")).strip()
            pose = str(d.get("pose", "")).strip()
            prop = str(d.get("prop", "none")).strip()
            if env in VALID_ENVIRONMENTS:
                base["environment"] = env
            if char in VALID_CHARACTERS:
                base["character"] = char
            if sec in VALID_CHARACTERS:
                base["secondary_character"] = sec
            if pose in VALID_POSES:
                base["pose"] = pose
            if prop in VALID_PROPS:
                base["prop"] = prop
            base["banner_text"] = str(d.get("banner_text", "")).strip()[:24]
        base["is_cta"] = idx == len(sentences) - 1
        final_scenes.append(base)

    return final_scenes
