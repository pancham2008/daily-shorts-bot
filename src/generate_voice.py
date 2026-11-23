"""Generate free neural voiceover MP3 + sentence-clean word-level karaoke timings via edge-tts."""

from __future__ import annotations

import asyncio
import re
import subprocess
from pathlib import Path
from typing import Any

from src.utils import atomic_write_json, get_logger

logger = get_logger("voiceover")

FALLBACK_VOICES = [
    "en-US-AndrewMultilingualNeural",
    "en-US-BrianMultilingualNeural",
    "en-US-GuyNeural",
    "en-US-ChristopherNeural",
]

EMPHASIS_WORDS = {
    "FREE", "TRAP", "HIDDEN", "FEE", "FEES", "SCAM", "TRICK", "STOP",
    "NEVER", "WAIT", "SECRET", "SUBSCRIBE", "YES", "NO", "TOTAL", "EXTRA",
}


def _probe_duration(audio_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
        ],
        text=True,
    ).strip()
    return max(2.0, float(out))


def _is_emphasized(word: str) -> bool:
    w = word.strip()
    if "$" in w or "%" in w:
        return True
    clean = re.sub(r"[^A-Za-z]", "", w).upper()
    return clean in EMPHASIS_WORDS


def _fallback_word_timings(script_text: str, duration: float) -> list[dict[str, Any]]:
    tokens = [w for w in re.split(r"\s+", script_text.strip()) if w]
    if not tokens:
        return []
    weights = [
        max(2, len(re.sub(r"[^A-Za-z0-9]", "", w))) + (2.5 if w.endswith((".", "!", "?")) else 0.0)
        for w in tokens
    ]
    total_w = sum(weights) or 1.0
    cur = 0.05
    usable = max(1.0, duration - 0.12)
    events: list[dict[str, Any]] = []
    for tok, wt in zip(tokens, weights):
        dur = usable * (wt / total_w)
        events.append(
            {
                "word": tok,
                "start": round(cur, 3),
                "end": round(cur + dur, 3),
                "emphasis": _is_emphasized(tok),
            }
        )
        cur += dur
    return events


def _attach_punctuation(word_events: list[dict[str, Any]], script_text: str) -> list[dict[str, Any]]:
    """Preserve punctuation cleanly without duplicating compound/em-dash words (fixes 'WITHOUT WITHOUT' & 'NO NO')."""
    normalized = re.sub(r"[—–]+", " ", script_text.strip())
    script_tokens = [w for w in re.split(r"\s+", normalized) if w]
    s_idx = 0
    for ev in word_events:
        clean_ev = re.sub(r"[^a-z0-9]", "", ev["word"].lower())
        for look in range(s_idx, min(len(script_tokens), s_idx + 4)):
            clean_st = re.sub(r"[^a-z0-9]", "", script_tokens[look].lower())
            if clean_st and clean_ev and clean_st == clean_ev:
                ev["word"] = script_tokens[look]
                s_idx = look + 1
                break
        ev["emphasis"] = _is_emphasized(ev["word"])
    return word_events


def group_words_into_captions(
    word_events: list[dict[str, Any]], max_words: int = 3
) -> list[dict[str, Any]]:
    """Group words into crisp 2-3 word chunks that NEVER cross sentence punctuation (. ! ? ;)."""
    captions: list[dict[str, Any]] = []
    bucket: list[dict[str, Any]] = []

    for ev in word_events:
        if "emphasis" not in ev:
            ev = dict(ev, emphasis=_is_emphasized(ev["word"]))
        bucket.append(ev)
        w = ev["word"].strip()
        ends_sentence = w.endswith((".", "!", "?", ";"))
        ends_clause = w.endswith((",", ":", "..."))
        if ends_sentence or len(bucket) >= max_words or (ends_clause and len(bucket) >= 2):
            captions.append(
                {
                    "text": " ".join(item["word"] for item in bucket),
                    "start": round(bucket[0]["start"], 3),
                    "end": round(bucket[-1]["end"], 3),
                    "words": list(bucket),
                    "ends_sentence": bool(ends_sentence),
                }
            )
            bucket = []

    if bucket:
        captions.append(
            {
                "text": " ".join(item["word"] for item in bucket),
                "start": round(bucket[0]["start"], 3),
                "end": round(bucket[-1]["end"], 3),
                "words": list(bucket),
                "ends_sentence": True,
            }
        )
    return captions


async def _synthesize_once(
    text: str,
    voice: str,
    rate: str,
    pitch: str,
    mp3_path: Path,
) -> list[dict[str, Any]]:
    import edge_tts

    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        boundary="WordBoundary",
    )
    word_events: list[dict[str, Any]] = []
    audio_bytes = 0
    with mp3_path.open("wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
                audio_bytes += len(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start_sec = chunk["offset"] / 10_000_000.0
                dur_sec = chunk["duration"] / 10_000_000.0
                word_events.append(
                    {
                        "word": chunk["text"],
                        "start": round(start_sec, 3),
                        "end": round(start_sec + dur_sec, 3),
                    }
                )
    if audio_bytes == 0:
        raise RuntimeError(f"No audio received from edge-tts for voice={voice}")
    return word_events


def generate_voiceover(
    script_text: str,
    mp3_path: Path,
    captions_json_path: Path,
    voice: str = "en-US-AndrewMultilingualNeural",
    rate: str = "+6%",
    pitch: str = "+0Hz",
    max_words_per_caption: int = 3,
) -> list[dict[str, Any]]:
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    candidates = [voice] + [v for v in FALLBACK_VOICES if v != voice]
    word_events: list[dict[str, Any]] = []
    last_err: Exception | None = None

    for cand in candidates:
        try:
            word_events = asyncio.run(_synthesize_once(script_text, cand, rate, pitch, mp3_path))
            logger.info("Synthesized voiceover with %s (%d word timings)", cand, len(word_events))
            break
        except Exception as exc:
            last_err = exc
            logger.warning("Voice %s failed (%s); trying fallback...", cand, exc)
    else:
        raise RuntimeError(f"All edge-tts voices failed: {last_err}")

    if word_events:
        word_events = _attach_punctuation(word_events, script_text)
    else:
        logger.info("WordBoundary empty; using duration-weighted timing fallback.")
        dur = _probe_duration(mp3_path)
        word_events = _fallback_word_timings(script_text, dur)

    captions = group_words_into_captions(word_events, max_words=max_words_per_caption)
    atomic_write_json(captions_json_path, captions, create_backup=False)
    return captions
