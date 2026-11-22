"""Generate free neural voiceover MP3 + word-level timings for torn-paper RED karaoke captions."""

import asyncio
import json
from pathlib import Path
from typing import Any

import edge_tts


async def _run_tts(text: str, voice: str, rate: str, pitch: str, mp3_path: Path) -> list[dict[str, Any]]:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    word_events: list[dict[str, Any]] = []
    with mp3_path.open("wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start_sec = chunk["offset"] / 10_000_000.0
                dur_sec = chunk["duration"] / 10_000_000.0
                word_events.append(
                    {
                        "word": chunk["text"],
                        "start": start_sec,
                        "end": start_sec + dur_sec,
                    }
                )
    return word_events


def group_words_into_captions(word_events: list[dict[str, Any]], max_words: int = 3) -> list[dict[str, Any]]:
    captions: list[dict[str, Any]] = []
    bucket: list[dict[str, Any]] = []
    for ev in word_events:
        bucket.append(ev)
        ends_sentence = ev["word"].endswith((".", "!", "?", ";", ":"))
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
    rate: str = "-2%",
    pitch: str = "-2Hz",
    max_words_per_caption: int = 3,
) -> list[dict[str, Any]]:
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    attempts = [
        (voice, rate, pitch),
        ("en-US-GuyNeural", "-2%", "-2Hz"),
        ("en-US-ChristopherNeural", "+0%", "+0Hz"),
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

    captions = group_words_into_captions(word_events, max_words=max_words_per_caption)
    captions_json_path.write_text(json.dumps(captions, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return captions
