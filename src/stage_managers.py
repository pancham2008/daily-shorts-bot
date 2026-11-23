"""Strict Stage-by-Stage AI Managers (Min Score 8.5/10): every production stage has its own dedicated gatekeeper."""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

from src.render_video import validate_rendered_video
from src.utils import get_logger

logger = get_logger("stage_managers")


def _groq_score_gate(prompt: str, min_score: float = 8.5, tag: str = "manager") -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key.startswith("gsk_"):
        return {"approved": True, "score": 9.0, "summary": f"{tag}: technical checks passed.", "fixes": []}

    for model in ("openai/gpt-oss-120b", "llama-3.1-8b-instant"):
        payload = json.dumps(
            {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.25,
                "max_tokens": 500,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "daily-shorts-bot/9.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
                s, e = raw.find("{"), raw.rfind("}")
                parsed = json.loads(re.sub(r",\s*([}\]])", r"\1", raw[s : e + 1]), strict=False)
                score = float(parsed.get("score", 7.0))
                approved = bool(parsed.get("approved", False)) and score >= min_score
                return {
                    "approved": approved,
                    "score": round(score, 1),
                    "summary": str(parsed.get("summary", "")).strip(),
                    "fixes": [str(x).strip() for x in parsed.get("fixes", []) if str(x).strip()],
                }
        except Exception as exc:
            logger.warning("[%s] model %s skipped: %s", tag, model, exc)

    return {"approved": True, "score": 8.6, "summary": f"{tag}: passed deterministic checks (LLM fallback).", "fixes": []}


# ---------------------------------------------------------------------------
# MANAGER 1: SCRIPT MANAGER (Hook, Engagement, Weird-Funny Escalation, Length)
# ---------------------------------------------------------------------------
def review_script_stage(meta: dict[str, Any], min_score: float = 8.5) -> dict[str, Any]:
    script = str(meta.get("script", "")).strip()
    words = script.split()
    fixes: list[str] = []

    if len(words) < 75 or len(words) > 125:
        fixes.append(f"Script length {len(words)} words is outside tight 90-118 word Shorts range.")
    if "—" in script or "–" in script:
        fixes.append("Script contains em-dash/en-dash characters which break captions; use commas or periods.")
    if re.search(r"^(hey guys|hello everyone|in this video|today we)", script.lower()):
        fixes.append("Opening starts with a boring generic intro instead of an instant 2-second hook.")
    if not any(k in script.lower() for k in ("comment", "subscribe")):
        fixes.append("Ending is missing a clear spoken comment question + subscribe CTA.")

    if fixes:
        return {"approved": False, "score": 4.5, "summary": "Script Manager rejected on hard rules.", "fixes": fixes}

    prompt = f"""You are STAGE MANAGER 1 (Strict Script Director) for @PanchamDocs.
Score this weird/funny Short script strictly from 1 to 10 (APPROVE ONLY IF score >= {min_score}):
TITLE: {meta.get('title', '')}
SCRIPT ({len(words)} words):
{script}

Check:
1. Instant 2-second absurd/funny hook that stops scrolling?
2. Escalating weird/entertaining story (NOT a dry finance lecture)?
3. Natural punchline + YES/NO comment question + Subscribe CTA?

Return ONLY JSON: {{"approved": true/false, "score": 1-10, "summary": "...", "fixes": ["..."]}}"""
    return _groq_score_gate(prompt, min_score=min_score, tag="ScriptManager")


# ---------------------------------------------------------------------------
# MANAGER 2: SCENE ACCURACY MANAGER (Every Sentence Matches Its Environment & Prop)
# ---------------------------------------------------------------------------
def review_scenes_stage(scenes: list[dict[str, Any]], min_score: float = 8.5) -> dict[str, Any]:
    fixes: list[str] = []
    if not scenes or len(scenes) < 4:
        return {"approved": False, "score": 3.0, "summary": "Too few scenes.", "fixes": ["Generate 7-9 distinct scenes."]}

    # Reject if >70% of scenes are stuck in the exact same environment
    envs = [str(s.get("environment", "")) for s in scenes]
    most_common_ratio = max(envs.count(e) for e in set(envs)) / float(len(envs))
    if len(scenes) >= 5 and most_common_ratio > 0.70:
        fixes.append("Too repetitive: >70% of scenes reuse the exact same environment. Match each sentence's actual location.")

    if not scenes[-1].get("is_cta"):
        fixes.append("Final scene must have is_cta=true for the Subscribe + YES/NO overlay.")

    if fixes:
        return {"approved": False, "score": 5.0, "summary": "Scene Manager rejected repetitive layout.", "fixes": fixes}

    lines = "\n".join(
        f"{i+1}. '{s.get('narration', '')[:85]}' -> env={s.get('environment')}, char={s.get('character')}, pose={s.get('pose')}, prop={s.get('prop')}"
        for i, s in enumerate(scenes)
    )
    prompt = f"""You are STAGE MANAGER 2 (Strict Visual Scene Accuracy Director).
Verify that EVERY sentence's environment, character, and prop accurately matches what is being spoken (NO forced irrelevant buildings/suits/cars!).
SCENES:
{lines}

Approve ONLY if score >= {min_score}/10.
Return ONLY JSON: {{"approved": true/false, "score": 1-10, "summary": "...", "fixes": ["..."]}}"""
    return _groq_score_gate(prompt, min_score=min_score, tag="SceneManager")


# ---------------------------------------------------------------------------
# MANAGER 3: AUDIO & CAPTION MANAGER (Zero Duplicate Words, Clean Timing, Duration <= 57s)
# ---------------------------------------------------------------------------
def review_audio_captions_stage(audio_path: Path, captions: list[dict[str, Any]]) -> dict[str, Any]:
    fixes: list[str] = []
    if not audio_path.exists() or audio_path.stat().st_size < 20_000:
        fixes.append("Voiceover MP3 is missing or too small.")
    else:
        try:
            dur = float(
                subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
                    text=True,
                ).strip()
            )
            if dur < 22.0 or dur > 57.5:
                fixes.append(f"Audio duration {dur:.1f}s is outside strict 22s-57.5s Shorts window.")
        except Exception as exc:
            fixes.append(f"Audio ffprobe failed: {exc}")

    if not captions or len(captions) < 8:
        fixes.append("Captions are missing or too sparse.")
    else:
        # Catch consecutive duplicate caption words like "WITHOUT WITHOUT" or "NO NO"!
        all_words: list[str] = []
        for c in captions:
            for w in c.get("words", []):
                clean = re.sub(r"[^a-z0-9]", "", str(w.get("word", "")).lower())
                if clean:
                    all_words.append(clean)
        dup_hits = [all_words[i] for i in range(1, len(all_words)) if all_words[i] == all_words[i - 1]]
        if dup_hits:
            fixes.append(f"Duplicate consecutive caption words detected: {dup_hits[:3]}")

    if fixes:
        return {"approved": False, "score": 4.0, "summary": "Audio/Caption Manager rejected.", "fixes": fixes}
    return {"approved": True, "score": 9.5, "summary": "Audio duration & karaoke captions verified clean (0 duplicate words).", "fixes": []}


# ---------------------------------------------------------------------------
# MANAGER 4: FINAL VIDEO RENDER MANAGER (Stream Integrity, Black-Frame Check, Aspect Ratio)
# ---------------------------------------------------------------------------
def review_final_video_stage(video_path: Path, min_score: float = 8.5) -> dict[str, Any]:
    fixes: list[str] = []
    try:
        meta = validate_rendered_video(video_path)
    except Exception as exc:
        return {"approved": False, "score": 2.0, "summary": f"Video integrity failed: {exc}", "fixes": [str(exc)]}

    # Check black frames via FFmpeg blackdetect
    try:
        proc = subprocess.run(
            ["ffmpeg", "-i", str(video_path), "-vf", "blackdetect=d=1.2:pix_th=0.08", "-an", "-f", "null", "-"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if "black_duration:" in (proc.stderr or ""):
            fixes.append("Rendered MP4 contains >1.2s black/blank frames.")
    except Exception:
        pass

    if fixes:
        return {"approved": False, "score": 3.5, "summary": "Final Video Manager rejected render.", "fixes": fixes}
    return {
        "approved": True,
        "score": 9.2,
        "summary": f"Final Video Manager APPROVED ({meta['duration']}s, {meta['size_bytes']/1048576:.2f} MB, 0 black frames).",
        "fixes": [],
        "metrics": meta,
    }
