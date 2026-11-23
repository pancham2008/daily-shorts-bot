"""Continuity-Locked AI Film Art Director: maintains consistent protagonist/world across every sentence and writes crisp, literal 8-step FLUX cinema prompts."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any

from src.utils import get_logger, retry_with_backoff

logger = get_logger("scene_director")

VALID_CAMS = ["zoom_in", "zoom_out", "pan_right", "pan_left"]
VALID_ATMOSPHERES = ["rain_storm", "mist_fog", "dust_indoors", "sun_rays", "none"]


def _split_into_sentences(script_text: str) -> list[str]:
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script_text.strip()) if s.strip()]
    merged: list[str] = []
    for p in parts:
        if merged and len(merged[-1].split()) < 6:
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    return merged[:15] if merged else [script_text.strip()]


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


def _sanitize_no_text(prompt: str) -> str:
    """Strip phrases that cause FLUX to render garbled text inside images."""
    cleaned = re.sub(r"\b(sign\s+reading|banner\s+saying|text\s+saying|words\s+on|labeled)\b[^,.]*", "", prompt, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def direct_scenes_for_script(script_text: str, topic: str) -> list[dict[str, Any]]:
    sentences = _split_into_sentences(script_text)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if not api_key.startswith("gsk_"):
        return [
            {
                "scene_number": i + 1,
                "narration": sent,
                "image_prompt": f"Cinematic 35mm documentary film still vividly depicting {sent}, natural realistic faces, dramatic lighting, vertical 9:16 composition",
                "camera": VALID_CAMS[i % len(VALID_CAMS)],
                "atmosphere": "dust_indoors" if i % 2 == 0 else "mist_fog",
                "is_cta": i == len(sentences) - 1,
            }
            for i, sent in enumerate(sentences)
        ]

    numbered = "\n".join(f"{i+1}. {s}" for i, s in enumerate(sentences))
    prompt = f"""You are a Hollywood Cinematographer & Art Director creating a storyboard for FLUX.1-schnell (8-step ultra-detailed realistic documentary film stills).

TOPIC: {topic}
SENTENCES:
{numbered}

STRICT RULES:
1. First define ONE "visual_anchor" (10-15 words describing the main protagonist's age/clothes and the story's era/color tone) so the entire video looks like ONE cohesive Netflix movie!
2. For EVERY sentence 1..{len(sentences)}, write a concrete, hyper-detailed 28-40 word "image_prompt" that LITERALLY shows what is happening in THAT exact sentence (specific objects, exact camera angle like close-up/wide-shot/low-angle, realistic human emotion, authentic environment).
3. NEVER put text, signs, letters, labels, or captions inside "image_prompt".
4. "camera": one of zoom_in, zoom_out, pan_right, pan_left.
5. "atmosphere": one of rain_storm, mist_fog, dust_indoors, sun_rays, none (match the scene's actual environment!).

Return ONLY valid JSON:
{{
  "visual_anchor": "...",
  "scenes": [{{"index": 1, "image_prompt": "...", "camera": "zoom_in", "atmosphere": "mist_fog"}}, ...]
}}
Include EXACTLY {len(sentences)} scene items.
"""

    directed: list[dict[str, Any]] | None = None
    visual_anchor = ""
    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.1-8b-instant"):
        def _req() -> dict[str, Any]:
            payload = json.dumps(
                {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": "Return ONLY strictly valid JSON."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.45,
                    "max_tokens": 3600,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "daily-shorts-bot/12.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=55) as resp:
                raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
                parsed = _extract_json(raw)
                if not isinstance(parsed, dict) or not parsed.get("scenes"):
                    raise ValueError("Empty scenes")
                return parsed

        try:
            res = retry_with_backoff(_req, retries=2, base_delay=2.0, label=f"SceneDirector({model})")
            directed = res.get("scenes")
            visual_anchor = str(res.get("visual_anchor", "")).strip()
            logger.info("Scene Director locked visual anchor & %d cinema prompts via %s", len(sentences), model)
            break
        except Exception as exc:
            logger.warning("Scene Director model %s failed (%s)", model, exc)

    scenes: list[dict[str, Any]] = []
    for idx, sent in enumerate(sentences):
        img_prompt = f"Cinematic 35mm documentary film still vividly depicting {sent}, natural realistic textures, dramatic chiaroscuro lighting"
        cam = VALID_CAMS[idx % len(VALID_CAMS)]
        atm = "mist_fog" if any(k in sent.lower() for k in ("night", "storm", "ocean", "forest", "mountain", "dark")) else "dust_indoors"
        if directed and idx < len(directed) and isinstance(directed[idx], dict):
            d = directed[idx]
            p = _sanitize_no_text(str(d.get("image_prompt", "")).strip())
            c = str(d.get("camera", "")).strip()
            a = str(d.get("atmosphere", "")).strip()
            if len(p.split()) >= 12:
                img_prompt = f"{p}, {visual_anchor}" if (visual_anchor and visual_anchor.lower() not in p.lower() and idx > 0) else p
            if c in VALID_CAMS:
                cam = c
            if a in VALID_ATMOSPHERES:
                atm = a
        scenes.append(
            {
                "scene_number": idx + 1,
                "narration": sent,
                "image_prompt": img_prompt,
                "camera": cam,
                "atmosphere": atm,
                "is_cta": idx == len(sentences) - 1,
            }
        )
    return scenes
