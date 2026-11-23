"""AI Scene Director Manager: converts every sentence of a script into a rich, hyper-accurate FLUX visual prompt + camera motion."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any

from src.utils import get_logger, retry_with_backoff

logger = get_logger("scene_director")

VALID_CAMS = ["zoom_in", "zoom_out", "pan_right", "pan_left"]
VALID_MOTIONS = ["character_breathe", "bg_parallax"]
VALID_ATMOSPHERES = ["birds_sky", "mist_forest", "dust_indoors", "sun_rays", "none"]


def _split_into_sentences(script_text: str) -> list[str]:
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script_text.strip()) if s.strip()]
    merged: list[str] = []
    for p in parts:
        if merged and len(merged[-1].split()) < 6:
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    return merged[:14] if merged else [script_text.strip()]


def _extract_json(raw: str) -> Any:
    txt = (raw or "").strip()
    if "```" in txt:
        for part in txt.split("```"):
            s = part.strip()
            if s.startswith("json"):
                s = s[4:].strip()
            if s.startswith("{") and s.endswith("}"):
                txt = s
                break
    s_i, e_i = txt.find("{"), txt.rfind("}")
    if s_i == -1 or e_i <= s_i:
        raise ValueError("No JSON object in Scene Director output")
    return json.loads(re.sub(r",\s*([}\]])", r"\1", txt[s_i : e_i + 1]), strict=False)


def direct_scenes_for_script(script_text: str, topic: str) -> list[dict[str, Any]]:
    """Analyze every sentence and craft a vivid, literal, ultra-detailed visual prompt for FLUX.1-schnell."""
    sentences = _split_into_sentences(script_text)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if not api_key.startswith("gsk_"):
        return [
            {
                "scene_number": i + 1,
                "narration": sent,
                "image_prompt": f"Detailed natural cinematic scene illustrating: {sent}",
                "camera": VALID_CAMS[i % len(VALID_CAMS)],
                "motion_mode": VALID_MOTIONS[i % len(VALID_MOTIONS)],
                "atmosphere": "birds_sky" if i % 2 == 0 else "dust_indoors",
                "is_cta": i == len(sentences) - 1,
            }
            for i, sent in enumerate(sentences)
        ]

    numbered = "\n".join(f"{i+1}. {s}" for i, s in enumerate(sentences))
    prompt = f"""You are an Elite Film Art Director writing image prompts for FLUX.1-schnell.
Read EVERY sentence of this funny/weird story and write a hyper-specific, natural, richly detailed 25-35 word visual prompt that LITERALLY depicts what is happening in that exact sentence.

TOPIC: {topic}
SENTENCES:
{numbered}

STRICT VISUAL RULES:
- Literally show the exact animal, human, object, facial expression, and real environment mentioned in each sentence (e.g., if a squirrel signs a real estate deed, show a detailed furry squirrel holding an ink pen on a wooden desk in a warm Tennessee office with a shocked notary watching).
- NEVER put text, words, letters, or signs inside the image prompt.
- Vary camera angles (close-up, wide establishing shot, over-the-shoulder, low angle) so every scene feels like a real movie.
- "camera": one of zoom_in, zoom_out, pan_right, pan_left.
- "motion_mode": "character_breathe" (background calm, character gently moves) or "bg_parallax" (character anchored, background drifts).
- "atmosphere": one of birds_sky (outdoors/sky), mist_forest (woods/beach/night), dust_indoors (room/office/shop), sun_rays (dramatic daylight), none.

Return ONLY valid JSON:
{{"scenes": [{{"index": 1, "image_prompt": "...", "camera": "zoom_in", "motion_mode": "character_breathe", "atmosphere": "dust_indoors"}}, ...]}}
Include EXACTLY {len(sentences)} items.
"""

    directed: list[dict[str, Any]] | None = None
    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.1-8b-instant"):
        def _req() -> list[dict[str, Any]]:
            payload = json.dumps(
                {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": "Return ONLY valid JSON."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.5,
                    "max_tokens": 3200,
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
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
                parsed = _extract_json(raw)
                items = parsed.get("scenes") if isinstance(parsed, dict) else parsed
                if not isinstance(items, list) or not items:
                    raise ValueError("Empty scenes")
                return items

        try:
            directed = retry_with_backoff(_req, retries=2, base_delay=2.0, label=f"SceneDirector({model})")
            logger.info("Scene Director crafted %d bespoke FLUX art prompts via %s", len(sentences), model)
            break
        except Exception as exc:
            logger.warning("Scene Director model %s failed (%s)", model, exc)

    scenes: list[dict[str, Any]] = []
    for idx, sent in enumerate(sentences):
        img_prompt = f"Detailed natural cinematic scene vividly showing: {sent}"
        cam = VALID_CAMS[idx % len(VALID_CAMS)]
        mot = VALID_MOTIONS[idx % len(VALID_MOTIONS)]
        atm = "birds_sky" if any(k in sent.lower() for k in ("sky", "outside", "street", "town", "park", "beach", "cloud")) else ("mist_forest" if any(k in sent.lower() for k in ("forest", "woods", "night", "dark")) else "dust_indoors")
        if directed and idx < len(directed) and isinstance(directed[idx], dict):
            p = str(directed[idx].get("image_prompt", "")).strip()
            c = str(directed[idx].get("camera", "")).strip()
            if len(p) >= 20:
                img_prompt = p
            if c in VALID_CAMS:
                cam = c
            m = str(d_item.get("motion_mode", "")).strip() if (d_item := directed[idx]) else ""
            a = str(d_item.get("atmosphere", "")).strip() if d_item else ""
            if m in VALID_MOTIONS:
                mot = m
            if a in VALID_ATMOSPHERES:
                atm = a
        scenes.append(
            {
                "scene_number": idx + 1,
                "narration": sent,
                "image_prompt": img_prompt,
                "camera": cam,
                "motion_mode": mot,
                "atmosphere": atm,
                "is_cta": idx == len(sentences) - 1,
            }
        )
    return scenes
