"""3-Agent Forever Visual Evolution Team (₹0 Groq): upgrades every scene prompt with Hollywood micro-details, audits prompt richness before FLUX, and evolves visual_memory.json every run."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.utils import atomic_write_json, get_logger, retry_with_backoff, safe_read_json

logger = get_logger("visual_agents")

DEFAULT_VISUAL_MEMORY: dict[str, Any] = {
    "generation": 1,
    "master_visual_rules": [
        "Include foreground bokeh/depth elements for cinematic 3D layering.",
        "Specify exact lens focal length, lighting direction, and realistic micro-textures.",
        "Alternate close-ups, macro detail shots, and wide establishing shots.",
    ],
    "visual_avoid_rules": [
        "Avoid flat centered portraits with empty walls.",
        "Strictly forbid text, signs, letters, or watermarks inside images.",
    ],
    "latest_upgrade_note": "",
}


def load_visual_memory(path: Path) -> dict[str, Any]:
    data = safe_read_json(path, DEFAULT_VISUAL_MEMORY)
    merged = dict(DEFAULT_VISUAL_MEMORY)
    merged.update(data)
    return merged


def _groq_visual_json(prompt: str, max_tokens: int = 6000, tag: str = "VisualAgent") -> dict[str, Any] | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key.startswith("gsk_"):
        return None
    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
        def _req() -> dict[str, Any]:
            payload = json.dumps(
                {
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are an Oscar-winning Director of Photography & Concept Artist. Return ONLY strictly valid JSON.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.5,
                    "max_tokens": max_tokens,
                    "reasoning_effort": "low",
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "daily-shorts-bot/14.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
                s, e = raw.find("{"), raw.rfind("}")
                return json.loads(re.sub(r",\s*([}\]])", r"\1", raw[s : e + 1]), strict=False)

        try:
            return retry_with_backoff(_req, retries=2, base_delay=2.5, label=f"{tag}({model})")
        except Exception as exc:
            logger.warning("[%s] %s skipped: %s", tag, model, exc)
    return None


def score_prompt_detail_level(prompt: str) -> tuple[int, list[str]]:
    """Agent 2 (Deterministic Visual Richness Critic): checks lens, lighting, texture & depth richness."""
    p = str(prompt or "").lower()
    words = p.split()
    missing: list[str] = []

    if len(words) < 22:
        missing.append("too_short")
    if not any(k in p for k in ("close-up", "wide", "macro", "low-angle", "over-the-shoulder", "35mm", "85mm", "24mm", "lens", "shot")):
        missing.append("missing_camera_lens")
    if not any(k in p for k in ("light", "lighting", "shadow", "glow", "rim", "volumetric", "sunlight", "moonlight", "amber", "neon", "chiaroscuro")):
        missing.append("missing_lighting")
    if not any(k in p for k in ("texture", "rain", "dust", "fog", "grain", "weathered", "reflection", "steel", "wood", "glass", "sweat", "worn", "bokeh", "foreground")):
        missing.append("missing_micro_texture")

    score = max(1, 10 - len(missing) * 2)
    return score, missing


def enhance_scenes_with_visual_agents(
    scenes: list[dict[str, Any]],
    topic: str,
    visual_memory_path: Path,
) -> list[dict[str, Any]]:
    """Run Agent 1 (Cinematography Micro-Detail Enhancer) + Agent 2 (Visual Richness Critic) on all scenes."""
    mem = load_visual_memory(visual_memory_path)
    rules_block = "\n".join(f"  + {r}" for r in mem.get("master_visual_rules", [])[:5])
    avoid_block = "\n".join(f"  - {r}" for r in mem.get("visual_avoid_rules", [])[:4])

    scene_lines = "\n".join(
        f"{i+1}. narration='{s.get('narration', '')}' | draft_prompt='{s.get('image_prompt', '')}'"
        for i, s in enumerate(scenes)
    )

    prompt = f"""You are VISUAL AGENT 1 (Master Cinematographer & Micro-Detail Enhancer, Evolution Gen #{mem.get('generation', 1)}).
Upgrade EVERY draft_prompt below into a breathtaking, hyper-detailed 35-48 word FLUX.1-schnell movie still prompt that looks MORE detailed and cinematic than any previous video.

TOPIC: {topic}
EVOLVED MASTER VISUAL RULES (APPLY EVERY ONE):
{rules_block}

AVOID:
{avoid_block}

DRAFT SCENES ({len(scenes)} shots):
{scene_lines}

For EVERY scene 1..{len(scenes)}, add:
1. Exact lens & framing (e.g. '85mm shallow-DOF close-up', '24mm dramatic low-angle wide shot', 'macro detail shot').
2. Foreground depth object + midground subject action/emotion + detailed atmospheric background.
3. Tactile micro-textures (wet reflections, weathered fabric, dust motes in volumetric light beam, metallic scratches, skin texture).
4. Strictly ZERO text, signs, or letters inside the image.

Return ONLY valid JSON:
{{"enhanced_prompts": ["upgraded prompt 1", "upgraded prompt 2", ...]}}
Must contain EXACTLY {len(scenes)} prompts.
"""

    res = _groq_visual_json(prompt, max_tokens=6000, tag="VisualEnhancerAgent1")
    enhanced_list = res.get("enhanced_prompts") if isinstance(res, dict) else None

    upgraded_scenes: list[dict[str, Any]] = []
    avg_richness = 0.0

    for idx, sc in enumerate(scenes):
        copy_sc = dict(sc)
        cand = str(sc.get("image_prompt", "")).strip()
        if isinstance(enhanced_list, list) and idx < len(enhanced_list):
            e_txt = str(enhanced_list[idx]).strip()
            if len(e_txt.split()) >= 18:
                cand = e_txt

        # Agent 2: Richness Critic verifies lens + lighting + micro-texture floor!
        r_score, missing = score_prompt_detail_level(cand)
        if missing:
            boosts: list[str] = []
            if "missing_camera_lens" in missing:
                boosts.append("85mm shallow depth-of-field cinematic shot" if idx % 2 == 0 else "24mm dramatic low-angle wide shot")
            if "missing_lighting" in missing:
                boosts.append("volumetric amber rim lighting and deep chiaroscuro shadows")
            if "missing_micro_texture" in missing:
                boosts.append("out-of-focus foreground depth, hyper-realistic weathered textures and subtle atmospheric dust")
            cand = f"{cand}, {', '.join(boosts)}"
            r_score, _ = score_prompt_detail_level(cand)

        copy_sc["image_prompt"] = cand
        copy_sc["visual_richness_score"] = r_score
        avg_richness += r_score
        upgraded_scenes.append(copy_sc)

    avg_r = round(avg_richness / max(1, len(upgraded_scenes)), 1)
    logger.info("Visual Agents 1 & 2 upgraded %d scenes (Gen #%d, avg detail richness=%.1f/10)", len(upgraded_scenes), mem.get("generation", 1), avg_r)
    return upgraded_scenes


def evolve_visual_memory_after_run(
    visual_memory_path: Path,
    topic: str,
    board_score: float,
    board_summary: str,
) -> dict[str, Any]:
    """Agent 3 (Forever Visual Memory Evolver): learns from today's render & upgrades visual rules so tomorrow's scenes are even better!"""
    mem = load_visual_memory(visual_memory_path)
    prompt = f"""You are VISUAL AGENT 3 (Forever Visual Evolution Strategist for @PanchamDocs).
Today's video '{topic}' received a 10-Manager Board score of {board_score}/10.
Board verdict: {board_summary}

Current Visual Rules (Gen #{mem.get('generation', 1)}):
{json.dumps(mem, ensure_ascii=False)}

Propose ONE concrete cinematography upgrade to make tomorrow's FLUX.1-schnell scenes even MORE detailed, textured, atmospheric, and cinematic than today's.
Return ONLY valid JSON:
{{
  "master_visual_rules": ["3 to 5 crisp, high-impact cinematography rules"],
  "visual_avoid_rules": ["2 to 4 visual flaws to strictly forbid"],
  "latest_upgrade_note": "1-sentence summary of what leveled up for the next video"
}}"""

    updated = _groq_visual_json(prompt, max_tokens=1500, tag="VisualEvolverAgent3")
    mem["generation"] = int(mem.get("generation", 1)) + 1
    mem["updated_at"] = datetime.now(timezone.utc).isoformat()
    if isinstance(updated, dict):
        if updated.get("master_visual_rules"):
            mem["master_visual_rules"] = [str(x).strip() for x in updated["master_visual_rules"]][:5]
        if updated.get("visual_avoid_rules"):
            mem["visual_avoid_rules"] = [str(x).strip() for x in updated["visual_avoid_rules"]][:4]
        if updated.get("latest_upgrade_note"):
            mem["latest_upgrade_note"] = str(updated["latest_upgrade_note"]).strip()[:220]

    atomic_write_json(visual_memory_path, mem)
    logger.info("Visual Agent 3 evolved visual_memory.json -> Gen #%d: %s", mem["generation"], mem.get("latest_upgrade_note", ""))
    return mem
