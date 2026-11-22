"""Generate snappy neural voiceover MP3 + GUARANTEED word-level timings for torn-paper RED captions."""

import asyncio
import inspect
import json
import subprocess
from pathlib import Path
from typing import Any

import edge_tts


def _probe_duration(audio_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        text=True,
    ).strip()
    return max(1.0, float(out))


async def _run_tts(text: str, voice: str, rate: str, pitch: str, mp3_path: Path) -> list[dict[str, Any]]:
    kwargs: dict[str, Any] = {"text": text, "voice": voice, "rate": rate, "pitch": pitch}
    sig = inspect.signature(edge_tts.Communicate.__init__)
    if "boundary" in sig.parameters:
        kwargs["boundary"] = "WordBoundary"

    communicate = edge_tts.Communicate(**kwargs)
    word_events: list[dict[str, Any]] = []
    with mp3_path.open("wb") as audio_file:
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_file.write(chunk["data"])
            elif ctype == "WordBoundary":
                start_sec = chunk["offset"] / 10_000_000.0
                dur_sec = max(0.08, chunk["duration"] / 10_000_000.0)
                word_events.append(
                    {"word": chunk["text"], "start": start_sec, "end": start_sec + dur_sec}
                )
    return word_events


def _fallback_word_timings(script_text: str, total_duration: float) -> list[dict[str, Any]]:
    """Bulletproof fallback if WordBoundary events are ever empty: weight duration by word length."""
    words = [w for w in script_text.split() if w.strip()]
    if not words:
        return []
    weights = [max(2, len(w)) + (3 if w.endswith((".", "!", "?")) else 0) for w in words]
    total_w = float(sum(weights))
    usable_dur = max(0.5, total_duration - 0.15)
    cur = 0.05
    events: list[dict[str, Any]] = []
    for w, wt in zip(words, weights):
        dur = usable_dur * (wt / total_w)
        events.append({"word": w, "start": cur, "end": cur + dur})
        cur += dur
    return events


def group_words_into_captions(word_events: list[dict[str, Any]], max_words: int = 3) -> list[dict[str, Any]]:
    captions: list[dict[str, Any]] = []
    bucket: list[dict[str, Any]] = []
    for ev in word_events:
        bucket.append(ev)
        ends_sentence = str(ev["word"]).endswith((".", "!", "?", ";", ":"))
        if len(bucket) >= max_words or ends_sentence:
            captions.append(
                {
                    "text": " ".join(item["word"] for item in bucket),
                    "start": bucket[0]["start"],
                    "end": bucket[-1]["end"],
                    "words": bucket,
                }
            )
            bucket = []
    if bucket:
        captions.append(
            {
                "text": " ".join(item["word"] for item in bucket),
                "start": bucket[0]["start"],
                "end": bucket[-1]["end"],
                "words": bucket,
            }
        )
    return captions


def generate_voiceover(
    script_text: str,
    mp3_path: Path,
    captions_json_path: Path,
    voice: str = "en-US-AndrewMultilingualNeural",
    rate: str = "+8%",
    pitch: str = "+0Hz",
    max_words_per_caption: int = 3,
) -> list[dict[str, Any]]:
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    attempts = [
        (voice, rate, pitch),
        (voice, "+6%", "-1Hz"),
        ("en-US-GuyNeural", "+6%", "-1Hz"),
        ("en-US-ChristopherNeural", "+4%", "-1Hz"),
    ]
    word_events: list[dict[str, Any]] = []
    last_err = None
    for v, r, p in attempts:
        try:
            word_events = asyncio.run(_run_tts(script_text, v, r, p, mp3_path))
            if mp3_path.exists() and mp3_path.stat().st_size > 1000:
                break
        except Exception as exc:
            last_err = exc
    else:
        raise RuntimeError(f"All edge-tts attempts failed: {last_err}")

    if not word_events:
        dur = _probe_duration(mp3_path)
        word_events = _fallback_word_timings(script_text, dur)

    captions = group_words_into_captions(word_events, max_words=max_words_per_caption)
    captions_json_path.write_text(json.dumps(captions, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return captions
