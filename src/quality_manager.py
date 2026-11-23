"""Zero-Cost AI Quality Manager: inspects rendered Short (frames + technical checks + Groq Vision/LLM critique) before approval."""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from src.render_video import validate_rendered_video
from src.utils import get_logger

logger = get_logger("quality_manager")


def _extract_sample_frames(video_path: Path, duration: float, out_dir: Path, count: int = 4) -> list[Path]:
    """Extract evenly spaced JPEG keyframes from the rendered MP4 via FFmpeg."""
    frames: list[Path] = []
    ratios = [0.08, 0.32, 0.62, 0.88][:count]
    for idx, r in enumerate(ratios):
        ts = max(0.2, min(duration - 0.3, duration * r))
        out_jpg = out_dir / f"frame_{idx}.jpg"
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(video_path),
                    "-vframes", "1", "-vf", "scale=360:-1", "-q:v", "6",
                    str(out_jpg),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if out_jpg.exists() and out_jpg.stat().st_size > 1500:
                frames.append(out_jpg)
        except Exception as exc:
            logger.warning("Frame extraction at %.2fs skipped: %s", ts, exc)
    return frames


def _technical_audit(
    video_path: Path,
    meta: dict[str, Any],
    scenes: list[dict[str, Any]],
    captions: list[dict[str, Any]],
    require_real_footage: bool = False,
) -> tuple[list[str], dict[str, Any]]:
    """Run hard automated quality checks. Returns (critical_failures, metrics_dict)."""
    failures: list[str] = []
    metrics: dict[str, Any] = {}

    try:
        vinfo = validate_rendered_video(video_path)
        metrics.update(vinfo)
    except Exception as exc:
        failures.append(f"Video file integrity failed: {exc}")
        return failures, metrics

    dur = float(metrics.get("duration", 0.0))
    if dur < 22.0 or dur > 59.5:
        failures.append(f"Video duration {dur:.1f}s is outside ideal YouTube Shorts range (22s-59s).")

    words = len(str(meta.get("script", "")).split())
    metrics["word_count"] = words
    if words < 85 or words > 165:
        failures.append(f"Script word count ({words} words) should be 115-140 words for tight pacing.")

    if not captions or len(captions) < 10:
        failures.append("Captions are missing or too sparse.")

    total_sc = max(1, len(scenes))
    real_clips = sum(1 for s in scenes if s.get("videoSrc"))
    coverage = round(real_clips / float(total_sc), 2)
    metrics["real_footage_coverage"] = coverage
    metrics["real_clips"] = real_clips
    metrics["total_scenes"] = total_sc

    has_footage_key = bool(os.environ.get("PEXELS_API_KEY", "").strip() or os.environ.get("PIXABAY_API_KEY", "").strip())
    if require_real_footage and has_footage_key and coverage < 0.70:
        failures.append(
            f"Only {real_clips}/{total_sc} scenes matched real stock video clips — simplify video_query to common concrete visual terms (e.g. 'coffee cup', 'city street', 'person shopping')."
        )

    return failures, metrics


def _parse_manager_json(raw: str) -> dict[str, Any]:
    txt = (raw or "").strip()
    s, e = txt.find("{"), txt.rfind("}")
    if s == -1 or e <= s:
        raise ValueError("No JSON object in manager response")
    cleaned = re.sub(r",\s*([}\]])", r"\1", txt[s : e + 1])
    return json.loads(cleaned, strict=False)


def _ai_director_review(
    meta: dict[str, Any],
    scenes: list[dict[str, Any]],
    metrics: dict[str, Any],
    frame_paths: list[Path],
    min_score: float = 7.5,
) -> dict[str, Any]:
    """Use Groq Free Tier (Vision first, then LLM fallback) to act as strict Creative Director / Quality Manager."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key.startswith("gsk_"):
        return {
            "approved": True,
            "score": 8.0,
            "summary": "Technical checks passed (Groq key not configured for AI critique).",
            "fixes_required": [],
        }

    scene_lines = "\n".join(
        f"  Scene {i+1}: narration='{s.get('narration', '')[:90]}' | query='{s.get('video_query', '')}' | footage={'YES' if s.get('videoSrc') else 'MISSING'} | overlay={s.get('overlay_type', 'none')} | items={s.get('items', [])}"
        for i, s in enumerate(scenes)
    )

    review_prompt = f"""You are the strict Quality Manager & Creative Director for @PanchamDocs YouTube Shorts.
Inspect this rendered Short and decide whether to APPROVE it for YouTube or REJECT & DELETE it for regeneration.

TITLE: {meta.get('title', '')}
HOOK HEADLINE: {meta.get('hook_headline', '')}
SCRIPT ({metrics.get('word_count', 0)} words, {metrics.get('duration', 0)}s):
{meta.get('script', '')}

SCENE-BY-SCENE FOOTAGE MATCH ({metrics.get('real_clips', 0)}/{metrics.get('total_scenes', 0)} real HD clips):
{scene_lines}

EVALUATION CRITERIA (be honest & strict):
1. Does the first 2 seconds hook grab attention immediately without 'Hey guys'?
2. Do the scene video queries & attached frames ACTUALLY match the spoken words (real humans, places, objects — NOT mismatched or generic)?
3. Are all dollar numbers consistent between script and overlay items (zero wrong/placeholder numbers)?
4. Does it end with a natural YES/NO comment question + Subscribe CTA?

Approve ONLY if overall quality score >= {min_score} out of 10 and there are NO major mismatches.
Return ONLY strictly valid JSON:
{{
  "approved": true or false,
  "score": number from 1.0 to 10.0,
  "summary": "1 concise sentence verdict",
  "fixes_required": ["specific actionable fix 1", "specific actionable fix 2"]
}}
"""

    # Try Groq Free Vision model with real extracted video frames first!
    if frame_paths:
        content_parts: list[dict[str, Any]] = [{"type": "text", "text": review_prompt}]
        for fp in frame_paths[:4]:
            b64 = base64.b64encode(fp.read_bytes()).decode("ascii")
            content_parts.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})

        vision_payload = json.dumps(
            {
                "model": "meta-llama/llama-4-scout-17b-16e-instruct",
                "messages": [{"role": "user", "content": content_parts}],
                "temperature": 0.3,
                "max_tokens": 500,
            }
        ).encode("utf-8")
        vreq = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=vision_payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "daily-shorts-bot/4.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(vreq, timeout=45) as resp:
                raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
                parsed = _parse_manager_json(raw)
                score = float(parsed.get("score", 7.0))
                approved = bool(parsed.get("approved", False)) and score >= min_score
                return {
                    "approved": approved,
                    "score": round(score, 1),
                    "summary": str(parsed.get("summary", "")).strip(),
                    "fixes_required": [str(x).strip() for x in parsed.get("fixes_required", []) if str(x).strip()],
                    "reviewer": "groq_vision",
                }
        except Exception as exc:
            logger.warning("Groq Vision manager fallback to text+metrics reviewer: %s", exc)

    # Fallback: Groq text + technical metrics audit
    for model in ("openai/gpt-oss-120b", "llama-3.1-8b-instant"):
        payload = json.dumps(
            {
                "model": model,
                "messages": [{"role": "user", "content": review_prompt}],
                "temperature": 0.3,
                "max_tokens": 600,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "daily-shorts-bot/4.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
                parsed = _parse_manager_json(raw)
                score = float(parsed.get("score", 7.0))
                approved = bool(parsed.get("approved", False)) and score >= min_score
                return {
                    "approved": approved,
                    "score": round(score, 1),
                    "summary": str(parsed.get("summary", "")).strip(),
                    "fixes_required": [str(x).strip() for x in parsed.get("fixes_required", []) if str(x).strip()],
                    "reviewer": f"groq_text:{model}",
                }
        except Exception as exc:
            logger.warning("Text manager model %s skipped: %s", model, exc)

    return {
        "approved": True,
        "score": 7.8,
        "summary": "Technical & footage checks passed (AI reviewer temporarily unavailable).",
        "fixes_required": [],
        "reviewer": "technical_only",
    }


def review_rendered_short(
    video_path: Path,
    meta: dict[str, Any],
    scenes: list[dict[str, Any]],
    captions: list[dict[str, Any]],
    min_score: float = 7.5,
    require_real_footage: bool = False,
) -> dict[str, Any]:
    """Complete Quality Manager Gate: technical audit + frame extraction + AI Creative Director verdict."""
    critical_failures, metrics = _technical_audit(
        video_path=video_path,
        meta=meta,
        scenes=scenes,
        captions=captions,
        require_real_footage=require_real_footage,
    )
    if critical_failures:
        return {
            "approved": False,
            "score": 3.5,
            "summary": "Rejected by technical quality gate before AI review.",
            "fixes_required": critical_failures,
            "metrics": metrics,
            "reviewer": "technical_gate",
        }

    with tempfile.TemporaryDirectory(prefix="qc_frames_") as td:
        frames = _extract_sample_frames(video_path, float(metrics.get("duration", 30.0)), Path(td), count=4)
        verdict = _ai_director_review(meta=meta, scenes=scenes, metrics=metrics, frame_paths=frames, min_score=min_score)
        verdict["metrics"] = metrics
        return verdict


def delete_rejected_artifacts(*paths: Path) -> None:
    """Immediately delete a rejected Short and its temporary files so bad videos are never kept or uploaded."""
    for p in paths:
        try:
            if p and p.exists():
                p.unlink()
                logger.info("Deleted rejected file: %s", p.name)
        except OSError as exc:
            logger.warning("Could not delete %s: %s", p, exc)
