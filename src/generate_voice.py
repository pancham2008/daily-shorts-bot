"""Generate free neural voiceover MP3 + word-level caption timings using edge-tts."""

import asyncio
import json
from pathlib import Path
from typing import Any

import edge_tts


async def _synthesize(
    text: str,
    voice: str,
    rate: str,
    pitch: str,
    mp3_path: Path,
    max_words_per_caption: int = 4,
) -> list[dict[str, Any]]:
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

    return group_words_into_captions(word_events, max_words=max_words_per_caption)


def group_words_into_captions(
    word_events: list[dict[str, Any]], max_words: int = 4
) -> list[dict[str, Any]]:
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
                }
            )
            bucket = []

    if bucket:
        captions.append(
            {
                "text": " ".join(item["word"] for item in bucket),
                "start": bucket[0]["start"],
                "end": bucket[-1]["end"],
            }
        )
    return captions


def generate_voiceover(
    script_text: str,
    mp3_path: Path,
    captions_json_path: Path,
    voice: str = "en-US-AndrewMultilingualNeural",
    rate: str = "-4%",
    pitch: str = "-2Hz",
    max_words_per_caption: int = 4,
) -> list[dict[str, Any]]:
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    captions = asyncio.run(
        _synthesize(
            text=script_text,
            voice=voice,
            rate=rate,
            pitch=pitch,
            mp3_path=mp3_path,
            max_words_per_caption=max_words_per_caption,
        )
    )
    captions_json_path.write_text(
        json.dumps(captions, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return captions
