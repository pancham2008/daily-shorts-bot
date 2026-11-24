"""Dedicated 2-Agent Quality Duo:
Agent 1 (FlawHunterAgent): ONLY job is to hunt & list every flaw across script + scenes.
Agent 2 (FlawFixerAgent): ONLY job is to fix every single flaw Agent 1 found.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any

from src.scene_director import direct_scenes_for_script
from src.utils import get_logger

logger = get_logger("hunter_fixer")


def _call_groq_json(system_prompt: str, user_prompt: str, max_tokens: int = 3500, temperature: float = 0.3) -> dict[str, Any] | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key.startswith("gsk_"):
        return None

    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"):
        body_obj: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max(2400, max_tokens),
        }
        if "gpt-oss" in model:
            body_obj["reasoning_effort"] = "low"

        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(body_obj).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "daily-shorts-bot/15.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=55) as resp:
                raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"].get("content") or ""
                s, e = raw.find("{"), raw.rfind("}")
                if s == -1 or e <= s:
                    raise ValueError("No JSON object found")
                return json.loads(re.sub(r",\s*([}\]])", r"\1", raw[s : e + 1]), strict=False)
        except Exception as exc:
            logger.warning("[HunterFixer] model %s skipped: %s", model, exc)
    return None


def _local_hard_flaws(meta: dict[str, Any]) -> tuple[list[str], list[dict[str, Any]]]:
    """Deterministic zero-latency flaw scan before LLM Agent 1 runs."""
    script_flaws: list[str] = []
    scene_flaws: list[dict[str, Any]] = []

    script = str(meta.get("script", "")).strip()
    words = script.split()
    if len(words) < 150 or len(words) > 210:
        script_flaws.append(f"Script word count is {len(words)}; tighten strictly to 165-198 spoken words.")
    if "—" in script or "–" in script or ";" in script:
        script_flaws.append("Contains TTS-breaking em-dash, en-dash, or semicolon; replace with natural commas/periods.")
    if re.search(r"\b(YES|NO)\b", script):
        script_flaws.append("Contains ALL-CAPS YES/NO which TTS spells letter-by-letter; lowercase to 'yes' / 'no'.")
    if re.search(r"^(hey guys|hello everyone|welcome back|in this video|today we|did you know)", script.lower()):
        script_flaws.append("Opening line is a weak generic intro; start inside the dramatic crisis in the first 2 seconds.")
    if not any(k in script.lower() for k in ("comment", "subscribe")):
        script_flaws.append("Missing spoken comment question + subscribe CTA at the end.")

    for i, sc in enumerate(meta.get("scenes", []), start=1):
        p = str(sc.get("image_prompt", "")).strip()
        if len(p.split()) < 16:
            scene_flaws.append({"scene_number": i, "flaw": f"Scene {i} prompt is too short ({len(p.split())} words); add concrete subject, lighting, camera angle & texture details."})
        if re.search(r"\b(sign reading|banner saying|text saying|words written)\b", p, re.IGNORECASE):
            scene_flaws.append({"scene_number": i, "flaw": f"Scene {i} asks FLUX to draw text inside image; remove all in-image text."})

    return script_flaws, scene_flaws


def agent_1_hunt_flaws(meta: dict[str, Any], target_score: float = 8.8) -> dict[str, Any]:
    """AGENT 1 (Flaw Hunter): Dedicated ONLY to finding every flaw in script & scenes."""
    hard_script_flaws, hard_scene_flaws = _local_hard_flaws(meta)
    scenes = meta.get("scenes", [])
    scene_preview = "\n".join(
        f"  Scene {i+1}: narration='{str(s.get('narration', ''))[:100]}' | prompt='{str(s.get('image_prompt', ''))[:130]}'"
        for i, s in enumerate(scenes)
    )

    user_prompt = f"""YOU ARE AGENT 1: THE FLAW HUNTER (Your ONLY job is to find flaws — NEVER rewrite anything yourself).
Inspect this YouTube Short documentary package ruthlessly and list EVERY concrete flaw that keeps it below {target_score}/10:
1. Hook weakness (is the first 2 seconds an instant high-stakes crisis with a concrete time/number/detail?)
2. Vague facts (are exact years/dates, real locations, names, numbers, or physical mechanisms missing?)
3. Mid-story tension drop or flat ending CTA?
4. TTS naturalness issues (em-dashes, ALL-CAPS YES/NO, awkward pauses, word count outside 165-198)?
5. Scene-to-narration mismatches (does ANY scene prompt fail to literally depict its narration line or lack cinematic micro-detail)?

TITLE: {meta.get('title', '')}
HOOK HEADLINE: {meta.get('hook_headline', '')}
LOCATION STAMP: {meta.get('location_stamp', '')}
SCRIPT ({len(str(meta.get('script', '')).split())} words):
{meta.get('script', '')}

SCENES ({len(scenes)}):
{scene_preview}

Return ONLY valid JSON:
{{
  "score": 1.0-10.0,
  "has_flaws": true/false,
  "script_flaws": ["exact flaw 1", "exact flaw 2"],
  "scene_flaws": [{{"scene_number": 1, "flaw": "exact visual mismatch or missing detail"}}],
  "verdict": "1-sentence summary of biggest flaw(s)"
}}"""

    parsed = _call_groq_json(
        system_prompt="You are Agent 1 (Flaw Hunter). Your ONLY job is hunting flaws with laser precision. Never rewrite. Return ONLY valid JSON.",
        user_prompt=user_prompt,
        max_tokens=2200,
        temperature=0.2,
    )

    if not parsed:
        all_script = hard_script_flaws
        all_scenes = hard_scene_flaws
        score = 8.9 if (not all_script and not all_scenes) else 7.2
        return {
            "score": score,
            "has_flaws": bool(all_script or all_scenes),
            "script_flaws": all_script,
            "scene_flaws": all_scenes,
            "verdict": "Deterministic flaw scan completed.",
        }

    llm_script_flaws = [str(x).strip() for x in (parsed.get("script_flaws") or []) if str(x).strip()]
    llm_scene_flaws = [x for x in (parsed.get("scene_flaws") or []) if isinstance(x, dict) and x.get("flaw")]
    merged_script_flaws = list(dict.fromkeys(hard_script_flaws + llm_script_flaws))
    merged_scene_flaws = hard_scene_flaws + llm_scene_flaws
    score = round(float(parsed.get("score", 7.8)), 1)
    if hard_script_flaws:
        score = min(score, 7.5)

    return {
        "score": score,
        "has_flaws": bool(merged_script_flaws or merged_scene_flaws or score < target_score),
        "script_flaws": merged_script_flaws,
        "scene_flaws": merged_scene_flaws,
        "verdict": str(parsed.get("verdict", "")).strip(),
    }


def agent_2_fix_flaws(meta: dict[str, Any], flaw_report: dict[str, Any]) -> bool:
    """AGENT 2 (Flaw Fixer): Dedicated ONLY to fixing every flaw Agent 1 reported. Returns True if meta was updated."""
    script_flaws = flaw_report.get("script_flaws") or []
    scene_flaws = flaw_report.get("scene_flaws") or []
    changed = False

    # Part A: Fix Script Flaws (if any)
    if script_flaws or float(flaw_report.get("score", 9.0)) < 8.8:
        fix_prompt = f"""YOU ARE AGENT 2: THE FLAW FIXER (Your ONLY job is to fix every single flaw Agent 1 found).
Keep the same real-world documentary topic, and fix EVERY flaw below so the script becomes a 9.3/10 Netflix-grade Short.

CURRENT TITLE: {meta.get('title', '')}
CURRENT TOPIC: {meta.get('topic', '')}
CURRENT SCRIPT:
{meta.get('script', '')}

AGENT 1'S FLAW LIST (MUST FIX EVERY ITEM):
{json.dumps(script_flaws, indent=2)}
Agent 1 Verdict: {flaw_report.get('verdict', '')}

STRICT FIXING RULES:
1. Fix EVERY flaw listed above — add exact real year/date, city/facility, real names/roles, exact numbers/mechanism, and a visceral 2-second hook.
2. Length MUST be 165-198 spoken words. NO em-dashes (—), NO en-dashes (–), NO semicolons, NO brackets.
3. End with natural lowercase comment question + subscribe CTA (e.g., "Comment yes or no and subscribe for more untold true stories.").

Return ONLY valid JSON:
{{"title": "...", "hook_headline": "MAX 7 WORDS", "location_stamp": "CITY • YEAR", "script": "..."}}"""

        fixed = _call_groq_json(
            system_prompt="You are Agent 2 (Flaw Fixer). Your ONLY job is surgically fixing every flaw reported by Agent 1. Return ONLY valid JSON.",
            user_prompt=fix_prompt,
            max_tokens=3000,
            temperature=0.6,
        )
        if fixed and str(fixed.get("script", "")).strip():
            new_script = re.sub(r"[—–;]+", ", ", str(fixed["script"]).strip())
            new_script = re.sub(r"\bYES\b", "yes", new_script)
            new_script = re.sub(r"\bNO\b", "no", new_script)
            wc = len(new_script.split())
            if 145 <= wc <= 215:
                meta["script"] = new_script
                if fixed.get("title"):
                    t = str(fixed["title"]).strip()
                    meta["title"] = t if "#shorts" in t.lower() else f"{t[:66].strip()} #Shorts"
                if fixed.get("hook_headline"):
                    meta["hook_headline"] = str(fixed["hook_headline"]).strip()
                if fixed.get("location_stamp"):
                    meta["location_stamp"] = str(fixed["location_stamp"]).strip()[:28]
                logger.info("[Agent 2 Fixer] Upgraded script (%d words) — re-syncing scenes...", wc)
                meta["scenes"] = direct_scenes_for_script(meta["script"], str(meta.get("topic", "")))
                changed = True

    # Part B: Fix Scene Prompt Flaws (deterministic + LLM targeted scene repair)
    scenes = meta.get("scenes", [])
    if scenes:
        for sc in scenes:
            p = str(sc.get("image_prompt", "")).strip()
            cleaned = re.sub(
                r"\b(sign reading|banner saying|text saying|words written)\b[^,.]*",
                "weathered surface under dramatic lighting",
                p,
                flags=re.IGNORECASE,
            )
            if len(cleaned.split()) < 16:
                cleaned = (
                    f"{cleaned}, ultra-detailed photorealistic 35mm documentary cinema still, "
                    "dramatic chiaroscuro lighting, shallow depth of field, rich surface textures, 9:16 vertical, no text"
                )
            if cleaned != p:
                sc["image_prompt"] = cleaned
                changed = True

    if scene_flaws and scenes:
        flagged_nums = {int(f.get("scene_number", 0)) for f in scene_flaws if str(f.get("scene_number", "")).isdigit()}
        targets = [
            {"scene_number": i + 1, "narration": s.get("narration", ""), "current_prompt": s.get("image_prompt", "")}
            for i, s in enumerate(scenes)
            if (i + 1) in flagged_nums
        ]
        if targets:
            sc_prompt = f"""YOU ARE AGENT 2: THE FLAW FIXER (Scene Visual Repair Specialist).
Fix ONLY the flagged scenes below so each image_prompt literally depicts its exact narration sentence with rich 35mm cinema detail and ZERO in-image text.

AGENT 1 SCENE FLAWS:
{json.dumps(scene_flaws, indent=2)}

FLAGGED SCENES:
{json.dumps(targets, indent=2)}

Return ONLY valid JSON:
{{"fixed_scenes": [{{"scene_number": 1, "image_prompt": "28-40 word hyper-detailed literal cinema prompt, no text"}}]}}"""
            repaired = _call_groq_json(
                system_prompt="You are Agent 2 (Flaw Fixer). Fix every flagged scene prompt with literal narration accuracy and cinema detail. Return ONLY valid JSON.",
                user_prompt=sc_prompt,
                max_tokens=2600,
                temperature=0.45,
            )
            if repaired and isinstance(repaired.get("fixed_scenes"), list):
                for item in repaired["fixed_scenes"]:
                    num = int(item.get("scene_number", 0))
                    new_p = str(item.get("image_prompt", "")).strip()
                    if 1 <= num <= len(scenes) and len(new_p.split()) >= 14:
                        scenes[num - 1]["image_prompt"] = new_p
                        changed = True
                logger.info("[Agent 2 Fixer] Repaired %d flagged scene prompts.", len(repaired["fixed_scenes"]))

    return changed


def run_flaw_hunter_and_fixer_loop(
    meta: dict[str, Any],
    min_score: float = 8.8,
    max_rounds: int = 3,
) -> dict[str, Any]:
    """Run Agent 1 (Flaw Hunter) -> Agent 2 (Flaw Fixer) loop up to max_rounds, always keeping the best version."""
    best_score = 0.0
    best_snapshot: dict[str, Any] | None = None
    last_report: dict[str, Any] = {"score": 8.8, "has_flaws": False, "script_flaws": [], "scene_flaws": [], "verdict": ""}

    for r in range(1, max_rounds + 1):
        report = agent_1_hunt_flaws(meta, target_score=min_score)
        last_report = report
        score = float(report.get("score", 0.0))
        n_sf = len(report.get("script_flaws") or [])
        n_vf = len(report.get("scene_flaws") or [])
        logger.info(
            "[Agent 1 Hunter | Round %d/%d] score=%.1f/10 | script_flaws=%d | scene_flaws=%d | %s",
            r,
            max_rounds,
            score,
            n_sf,
            n_vf,
            report.get("verdict", ""),
        )

        if score >= best_score:
            best_score = score
            best_snapshot = {
                "title": meta.get("title"),
                "hook_headline": meta.get("hook_headline"),
                "location_stamp": meta.get("location_stamp"),
                "script": meta.get("script"),
                "scenes": [dict(s) for s in meta.get("scenes", [])],
            }

        if not report.get("has_flaws") and score >= min_score:
            logger.info("[Agent 1 Hunter] Clean pass (%.1f/10) on round %d!", score, r)
            break

        if r < max_rounds:
            logger.info("[Agent 2 Fixer | Round %d/%d] Fixing all flaws reported by Agent 1...", r, max_rounds)
            did_fix = agent_2_fix_flaws(meta, report)
            if not did_fix:
                break

    if best_snapshot and best_score > float(last_report.get("score", 0.0)):
        meta.update(best_snapshot)
        last_report["score"] = best_score

    return last_report
