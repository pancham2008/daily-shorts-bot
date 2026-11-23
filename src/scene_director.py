"""Fast-Cut Film Art Director (V13): splits long sentences into 16-22 rapid 3-4s visual beats with locked protagonist continuity for 8-step FLUX."""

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


def split_into_fast_beats(script_text: str, max_words_per_beat: int = 11, max_beats: int = 22) -> list[str]:
    """Break a 160-200 word script into 16-22 rapid visual beats (~3-4 seconds per image, ZERO boring 10s holds!)."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script_text.strip()) if s.strip()]
    beats: list[str] = []

    for sent in sentences:
        words = sent.split()
        if len(words) <= max_words_per_beat:
            beats.append(sent)
            continue

        # Try splitting cleanly on a natural clause boundary (comma or conjunction) near the midpoint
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

    # Merge tiny trailing fragments (< 4 words) so cuts feel snappy, not jarring
    cleaned: list[str] = []
    for b in beats:
        if cleaned and len(b.split()) < 4:
            cleaned[-1] = f"{cleaned[-1]} {b}"
        else:
            cleaned.append(b)
    return cleaned[:max_beats] if cleaned else [script_text.strip()]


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
    cleaned = re.sub(r"\b(sign\s+reading|banner\s+saying|text\s+saying|words\s+on|labeled)\b[^,.]*", "", prompt, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def direct_scenes_for_script(script_text: str, topic: str) -> list[dict[str, Any]]:
    """Create 16-22 rapid 3-4s cinematic FLUX shots with alternating shot scales (wide -> close-up -> detail)."""
    beats = split_into_fast_beats(script_text, max_words_per_beat=11, max_beats=22)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    shot_scales = ["dramatic close-up", "wide establishing shot", "extreme detail macro shot", "over-the-shoulder angle", "low-angle heroic shot"]

    if not api_key.startswith("gsk_"):
        return [
            {
                "scene_number": i + 1,
                "narration": beat,
                "image_prompt": f"{shot_scales[i % len(shot_scales)]}, cinematic 35mm documentary film still vividly showing {beat}, natural realistic lighting",
                "camera": VALID_CAMS[i % len(VALID_CAMS)],
                "atmosphere": "dust_indoors" if i % 2 == 0 else "mist_fog",
                "is_cta": i == len(beats) - 1,
            }
            for i, beat in enumerate(beats)
        ]

    numbered = "\n".join(f"{i+1}. {b}" for i, b in enumerate(beats))
    prompt = f"""You are a Hollywood Film Cinematographer designing a FAST-CUT (3-4 second per shot) storyboard for FLUX.1-schnell.

TOPIC: {topic}
VISUAL BEATS ({len(beats)} rapid cuts):
{numbered}

STRICT RULES:
1. Define ONE "visual_anchor" (10-14 words describing the main person's look/clothing and era/color grade) so all {len(beats)} shots look like ONE Netflix documentary.
2. For EVERY beat 1..{len(beats)}, write a vivid, literal 22-32 word "image_prompt" showing THAT exact beat.
3. ALTERNATE SHOT ANGLES on consecutive beats (e.g., Beat 1: intense close-up -> Beat 2: wide establishing shot -> Beat 3: macro detail shot) so the video feels alive and fast-paced!
4. NEVER put text, signs, words, or letters inside "image_prompt".
5. "camera": one of zoom_in, zoom_out, pan_right, pan_left.
6. "atmosphere": one of rain_storm, mist_fog, dust_indoors, sun_rays, none.

Return ONLY valid JSON:
{{
  "visual_anchor": "...",
  "scenes": [{{"index": 1, "image_prompt": "...", "camera": "zoom_in", "atmosphere": "mist_fog"}}, ...]
}}
Include EXACTLY {len(beats)} items.
"""

    directed: list[dict[str, Any]] | None = None
    visual_anchor = ""
    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
        def _req() -> dict[str, Any]:
            payload = json.dumps(
                {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": "Return ONLY strictly valid JSON."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.45,
                    "max_tokens": 6000,
                    "reasoning_effort": "low",
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "daily-shorts-bot/13.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
                parsed = _extract_json(raw)
                if not isinstance(parsed, dict) or not parsed.get("scenes"):
                    raise ValueError("Empty scenes")
                return parsed

        try:
            res = retry_with_backoff(_req, retries=2, base_delay=2.5, label=f"SceneDirector({model})")
            directed = res.get("scenes")
            visual_anchor = str(res.get("visual_anchor", "")).strip()
            logger.info("Fast-Cut Scene Director created %d rapid 3-4s shots via %s", len(beats), model)
            break
        except Exception as exc:
            logger.warning("Scene Director model %s failed (%s)", model, exc)

    scenes: list[dict[str, Any]] = []
    for idx, beat in enumerate(beats):
        img_prompt = f"{shot_scales[idx % len(shot_scales)]}, cinematic 35mm documentary still vividly showing {beat}, dramatic lighting"
        cam = VALID_CAMS[idx % len(VALID_CAMS)]
        atm = "mist_fog" if any(k in beat.lower() for k in ("night", "storm", "ocean", "forest", "dark")) else "dust_indoors"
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
                "narration": beat,
                "image_prompt": img_prompt,
                "camera": cam,
                "atmosphere": atm,
                "is_cta": idx == len(beats) - 1,
            }
        )
    return scenes
