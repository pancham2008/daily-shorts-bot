"""High-Tech 3D Animated Documentary Scene Director (V16):
Splits script into 16-22 rapid 3-4s visual beats and directs literal, ultra-clear high-tech 3D animated scenes (Gemini + Groq).
"""

from __future__ import annotations

import os
import re
from typing import Any

from src.llm_router import call_llm_json
from src.utils import get_logger

logger = get_logger("scene_director")

VALID_CAMS = ["zoom_in", "zoom_out", "pan_right", "pan_left"]
VALID_ATMOSPHERES = ["rain_storm", "mist_fog", "dust_indoors", "sun_rays", "none"]


def split_into_fast_beats(script_text: str, max_words_per_beat: int = 11, max_beats: int = 22) -> list[str]:
    """Break a 160-200 word script into 16-22 rapid visual beats (~3-4s per scene)."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script_text.strip()) if s.strip()]
    beats: list[str] = []

    for sent in sentences:
        words = sent.split()
        if len(words) <= max_words_per_beat:
            beats.append(sent)
            continue

        mid = len(words) // 2
        split_idx = mid
        for offset in range(0, min(5, mid)):
            for cand in (mid - offset, mid + offset):
                if 3 <= cand <= len(words) - 3:
                    w = words[cand - 1]
                    if w.endswith((",", ";", ":")) or words[cand].lower() in ("and", "but", "while", "when", "until", "because", "as"):
                        split_idx = cand
                        break
            else:
                continue
            break

        part_a = " ".join(words[:split_idx]).strip()
        part_b = " ".join(words[split_idx:]).strip()
        if part_a:
            beats.append(part_a)
        if part_b:
            beats.append(part_b)

    cleaned: list[str] = []
    for b in beats:
        if cleaned and len(b.split()) < 4:
            cleaned[-1] = f"{cleaned[-1]} {b}"
        else:
            cleaned.append(b)
    return cleaned[:max_beats] if cleaned else [script_text.strip()]


def _sanitize_no_text(prompt: str) -> str:
    cleaned = re.sub(r"\b(sign\s+reading|banner\s+saying|text\s+saying|words\s+on|labeled)\b[^,.]*", "", prompt, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def direct_scenes_for_script(script_text: str, topic: str) -> list[dict[str, Any]]:
    """Direct 16-22 literal, high-tech 3D animated visualization shots matching EVERY spoken beat."""
    beats = split_into_fast_beats(script_text, max_words_per_beat=11, max_beats=22)
    shot_scales = [
        "dramatic 3D animated close-up",
        "wide high-tech 3D animated establishing shot",
        "detailed 3D animated cutaway/macro visualization",
        "over-the-shoulder 3D animated angle",
        "low-angle heroic 3D animated shot",
    ]

    if not (os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GROQ_API_KEY", "").strip()):
        return [
            {
                "scene_number": i + 1,
                "narration": beat,
                "image_prompt": f"{shot_scales[i % len(shot_scales)]}, stylized high-tech 3D animation vividly visualizing: {beat}, dramatic volumetric lighting",
                "camera": VALID_CAMS[i % len(VALID_CAMS)],
                "atmosphere": "dust_indoors" if i % 2 == 0 else "mist_fog",
                "is_cta": i == len(beats) - 1,
            }
            for i, beat in enumerate(beats)
        ]

    numbered = "\n".join(f"{i+1}. {b}" for i, b in enumerate(beats))
    prompt = f"""You are a Lead 3D Animation Art Director (Arcane / Fern / Netflix High-Tech Animated Documentary style).
Design a FAST-CUT (3-4 second per shot) 100% AI-GENERATED 3D ANIMATED storyboard so viewers can INSTANTLY VISUALIZE every single spoken sentence!

TOPIC: {topic}
VISUAL BEATS ({len(beats)} rapid cuts):
{numbered}

STRICT RULES:
1. Define ONE "visual_anchor" (10-14 words describing the consistent 3D stylized character look, era, and color palette across all {len(beats)} shots).
2. For EVERY beat 1..{len(beats)}, write a CRYSTAL-CLEAR, LITERAL 24-34 word "image_prompt" in **high-tech 3D stylized animation** showing THAT exact action, object, mechanism, or emotion (NEVER vague metaphors, NEVER random unrelated objects!).
3. Use visual storytelling: show cutaway mechanisms, glowing highlights on key clues/flaws, expressive stylized 3D character faces, and alternating camera scales (wide -> close-up -> macro detail).
4. NEVER put readable text, signs, words, or letters inside "image_prompt".
5. "camera": one of zoom_in, zoom_out, pan_right, pan_left.
6. "atmosphere": one of rain_storm, mist_fog, dust_indoors, sun_rays, none.

Return ONLY valid JSON:
{{
  "visual_anchor": "...",
  "scenes": [{{"index": 1, "image_prompt": "...", "camera": "zoom_in", "atmosphere": "mist_fog"}}]
}}"""

    try:
        parsed = call_llm_json(
            system_prompt="You are a High-Tech 3D Animation Art Director. Return ONLY strictly valid JSON.",
            user_prompt=prompt,
            temperature=0.55,
            max_tokens=5000,
            tag="3DAnimDirector",
        )
        anchor = _sanitize_no_text(str(parsed.get("visual_anchor", "")).strip())
        by_idx = {int(s.get("index", 0)): s for s in (parsed.get("scenes") or []) if isinstance(s, dict)}
        out: list[dict[str, Any]] = []
        for i, beat in enumerate(beats):
            item = by_idx.get(i + 1) or {}
            raw_p = _sanitize_no_text(str(item.get("image_prompt", "")).strip())
            if len(raw_p.split()) < 14:
                raw_p = f"{shot_scales[i % len(shot_scales)]}, stylized high-tech 3D animation clearly visualizing {beat}, glowing focal detail, dramatic volumetric lighting"
            full_p = f"{raw_p}, {anchor}" if anchor and anchor.lower() not in raw_p.lower() else raw_p
            cam = str(item.get("camera", VALID_CAMS[i % len(VALID_CAMS)])).strip()
            atmo = str(item.get("atmosphere", "none")).strip()
            out.append(
                {
                    "scene_number": i + 1,
                    "narration": beat,
                    "image_prompt": full_p,
                    "camera": cam if cam in VALID_CAMS else VALID_CAMS[i % len(VALID_CAMS)],
                    "atmosphere": atmo if atmo in VALID_ATMOSPHERES else "none",
                    "is_cta": i == len(beats) - 1,
                }
            )
        logger.info("3D Animation Director built %d sentence-matched high-tech animated shots!", len(out))
        return out
    except Exception as exc:
        logger.warning("3D Animation Director fallback (%s) — using structured local beats.", exc)
        return [
            {
                "scene_number": i + 1,
                "narration": beat,
                "image_prompt": f"{shot_scales[i % len(shot_scales)]}, high-tech 3D stylized animation vividly visualizing {beat}, dramatic volumetric lighting, crisp visual clarity",
                "camera": VALID_CAMS[i % len(VALID_CAMS)],
                "atmosphere": "dust_indoors" if i % 2 == 0 else "mist_fog",
                "is_cta": i == len(beats) - 1,
            }
            for i, beat in enumerate(beats)
        ]
