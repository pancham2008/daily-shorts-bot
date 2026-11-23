"""Render a 1080x1920 Real-Footage Cinema Short via Remotion + Pexels/Pixabay HD clips with word-to-word sync & sidechain BGM/SFX."""

from __future__ import annotations

import json
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

from src.fetch_footage import fetch_scene_clips
from src.utils import atomic_write_json, get_logger

logger = get_logger("render_cinema")


def _probe_duration(audio_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
        ],
        text=True,
    ).strip()
    return max(3.0, float(out))


def sync_scenes_to_narration(
    scenes: list[dict[str, Any]],
    captions: list[dict[str, Any]],
    duration: float,
) -> list[dict[str, Any]]:
    """Map each scene's startSec/endSec directly to the exact spoken words of that scene's narration."""
    all_words: list[dict[str, Any]] = []
    for c in captions:
        for w in c.get("words", []):
            all_words.append(w)

    scene_word_counts = [len(str(s.get("narration", "")).split()) for s in scenes]
    total_scene_words = sum(scene_word_counts)

    synced: list[dict[str, Any]] = []
    if all_words and total_scene_words > 0:
        total_audio_words = len(all_words)
        cursor = 0
        for i, sc in enumerate(scenes):
            copy_sc = dict(sc)
            start_t = 0.0 if i == 0 else synced[-1]["endSec"]
            if i == len(scenes) - 1:
                end_t = round(duration, 3)
            else:
                share = max(1, round((scene_word_counts[i] / float(total_scene_words)) * total_audio_words))
                end_idx = min(total_audio_words - 1, cursor + share - 1)
                end_t = round(float(all_words[end_idx]["end"]), 3)
                end_t = max(start_t + 1.2, min(duration - 1.2, end_t))
                cursor = min(total_audio_words - 1, end_idx + 1)
            copy_sc["startSec"] = round(start_t, 3)
            copy_sc["endSec"] = round(end_t, 3)
            synced.append(copy_sc)
        return synced

    # Fallback: proportional split
    n = max(1, len(scenes))
    step = duration / float(n)
    for i, sc in enumerate(scenes):
        copy_sc = dict(sc)
        copy_sc["startSec"] = round(i * step, 3)
        copy_sc["endSec"] = round(duration if i == n - 1 else (i + 1) * step, 3)
        synced.append(copy_sc)
    return synced


def _add_sfx(buf: np.ndarray, start_sec: float, clip: np.ndarray, sr: int, gain: float) -> None:
    idx = int(start_sec * sr)
    if 0 <= idx < len(buf):
        end = min(len(buf), idx + len(clip))
        buf[idx:end] += clip[: end - idx] * gain


def build_sfx_wav(duration: float, scenes: list[dict[str, Any]], out_wav: Path, sr: int = 22050) -> Path:
    n = int((duration + 1.0) * sr)
    buf = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(2026)

    wn = int(sr * 0.22)
    wt = np.linspace(0.0, 0.22, wn, endpoint=False, dtype=np.float32)
    whoosh = np.convolve(
        rng.normal(0.0, 1.0, wn).astype(np.float32),
        np.ones(15, dtype=np.float32) / 15.0,
        mode="same",
    ) * (np.sin(np.pi * wt / 0.22) ** 1.8)

    pn = int(sr * 0.07)
    pt = np.linspace(0.0, 0.07, pn, endpoint=False, dtype=np.float32)
    pop = np.sin(2.0 * np.pi * np.cumsum(260.0 + 480.0 * np.exp(-38.0 * pt)) / float(sr)).astype(np.float32) * np.exp(-30.0 * pt)

    cn = int(sr * 0.34)
    ct = np.linspace(0.0, 0.34, cn, endpoint=False, dtype=np.float32)
    cash = (0.55 * np.sin(2.0 * np.pi * 1567.98 * ct) + 0.35 * np.sin(2.0 * np.pi * 2093.0 * ct)).astype(np.float32) * np.exp(-9.5 * ct)

    rn = int(sr * 0.42)
    rt = np.linspace(0.0, 0.42, rn, endpoint=False, dtype=np.float32)
    chime = (
        0.4 * np.sin(2.0 * np.pi * 523.25 * rt)
        + 0.35 * np.sin(2.0 * np.pi * 659.25 * rt)
        + 0.3 * np.sin(2.0 * np.pi * 783.99 * rt)
    ).astype(np.float32) * np.exp(-6.5 * rt)

    _add_sfx(buf, 0.03, pop, sr, 0.50)

    for i, sc in enumerate(scenes):
        ts = float(sc.get("startSec", 0.0))
        overlay = sc.get("overlay_type", "none")
        if i > 0:
            _add_sfx(buf, max(0.0, ts - 0.06), whoosh, sr, 0.42)
        if overlay in ("price_tag", "receipt_card"):
            _add_sfx(buf, ts + 0.12, cash, sr, 0.30)
        elif overlay == "cta_subscribe":
            _add_sfx(buf, ts + 0.10, chime, sr, 0.35)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((np.clip(buf, -0.95, 0.95) * 32767).astype(np.int16).tobytes())
    return out_wav


def build_warm_bgm_wav(
    duration: float,
    out_wav: Path,
    twist_drop_sec: float | None = None,
    sr: int = 22050,
) -> Path:
    n = int((duration + 1.0) * sr)
    t = np.linspace(0.0, n / float(sr), n, endpoint=False, dtype=np.float32)
    beat = 60.0 / 96.0
    chords = [
        (73.42, [220.0, 261.63, 329.63]),
        (65.41, [196.0, 246.94, 293.66]),
        (58.27, [174.61, 220.0, 261.63]),
        (61.74, [164.81, 220.0, 293.66]),
    ]
    c_idx = (t / (beat * 4.0)).astype(np.int32) % len(chords)
    sub, pad = np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    for ci, (bf, notes) in enumerate(chords):
        m = c_idx == ci
        if np.any(m):
            tm = t[m]
            sub[m] = 0.50 * np.sin(2.0 * np.pi * bf * tm) * np.exp(-2.4 * ((tm % (beat * 2.0)) / (beat * 2.0)))
            pad[m] = sum(0.16 * np.sin(2.0 * np.pi * f * tm) for f in notes) * (0.7 + 0.3 * np.sin(np.pi * tm))
    mix = np.convolve(sub + pad * 0.55, np.ones(11, dtype=np.float32) / 11.0, mode="same")

    if twist_drop_sec is not None and 2.0 < twist_drop_sec < duration - 2.0:
        d_start = int(max(0.0, twist_drop_sec - 0.35) * sr)
        d_end = int(min(duration, twist_drop_sec) * sr)
        ramp = int(0.04 * sr)
        if d_end > d_start + 2 * ramp:
            mix[d_start : d_start + ramp] *= np.linspace(1.0, 0.0, ramp, dtype=np.float32)
            mix[d_start + ramp : d_end - ramp] = 0.0
            mix[d_end - ramp : d_end] *= np.linspace(0.0, 1.0, ramp, dtype=np.float32)

    fade = min(n // 4, int(1.0 * sr))
    mix[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    mix[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    mix = np.clip(mix / max(1e-5, float(np.max(np.abs(mix)))) * 0.85, -1.0, 1.0)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())
    return out_wav


def validate_rendered_video(video_path: Path) -> dict[str, Any]:
    if not video_path.exists():
        raise FileNotFoundError(f"Rendered video missing: {video_path}")
    size_bytes = video_path.stat().st_size
    if size_bytes < 50_000:
        raise ValueError(f"Rendered video is too small ({size_bytes} bytes).")

    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,width,height",
            "-of", "json", str(video_path),
        ],
        text=True,
    )
    info = json.loads(raw)
    streams = info.get("streams", [])
    has_video = any(s.get("codec_type") == "video" for s in streams)
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    duration = float(info.get("format", {}).get("duration", 0.0))

    if not has_video or not has_audio:
        raise ValueError(f"Rendered video missing stream (video={has_video}, audio={has_audio}).")
    if duration < 5.0 or duration > 61.0:
        raise ValueError(f"Rendered Short duration out of bounds: {duration:.2f}s.")
    return {"size_bytes": size_bytes, "duration": round(duration, 2), "has_video": has_video, "has_audio": has_audio}


def render_short_video(
    audio_path: Path,
    captions: list[dict[str, Any]],
    output_mp4: Path,
    badge_text: str,
    hook_headline: str,
    brand_tag: str,
    scenes: list[dict[str, Any]] | None = None,
    bgm_volume: float = 0.16,
    gl_renderer: str = "swangle",
    **kwargs: Any,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    repo_root = Path(__file__).resolve().parent.parent
    remotion_dir = repo_root / "remotion"
    public_dir = remotion_dir / "public"
    clips_dir = public_dir / "clips"
    public_dir.mkdir(parents=True, exist_ok=True)

    duration = _probe_duration(audio_path)
    raw_scenes = scenes or [{"narration": "", "video_query": "city street", "overlay_type": "none", "items": []}]

    # 1. Word-to-word scene timing alignment
    synced_scenes = sync_scenes_to_narration(raw_scenes, captions, duration)

    # 2. Download real HD stock video clips matching EVERY scene's exact visual query
    synced_scenes = fetch_scene_clips(synced_scenes, clips_dir)

    twist_drop_sec = float(synced_scenes[2]["startSec"]) if len(synced_scenes) >= 4 else None

    # 3. Mix Voice + Sidechain-Ducked BGM + Per-Scene SFX
    repo_bgm = repo_root / "bgm.mp3"
    tmp_bgm = None
    if repo_bgm.exists():
        bgm_in = repo_bgm
    else:
        tmp_bgm = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_bgm.close()
        bgm_in = build_warm_bgm_wav(duration, Path(tmp_bgm.name), twist_drop_sec=twist_drop_sec)

    tmp_sfx = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_sfx.close()
    sfx_in = build_sfx_wav(duration, synced_scenes, Path(tmp_sfx.name))

    mixed_audio = public_dir / "mixed_audio.mp3"
    try:
        filter_complex = (
            f"[0:a]asplit=2[vo][vo_sc];"
            f"[1:a]volume={bgm_volume}[bg_raw];"
            f"[bg_raw][vo_sc]sidechaincompress=threshold=0.04:ratio=5:attack=25:release=250[bg_duck];"
            f"[2:a]volume=0.45[fx];"
            f"[vo][bg_duck][fx]amix=inputs=3:duration=first:dropout_transition=2[aout]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(audio_path),
                "-stream_loop", "-1", "-i", str(bgm_in),
                "-i", str(sfx_in),
                "-filter_complex", filter_complex,
                "-map", "[aout]",
                "-c:a", "libmp3lame", "-b:a", "192k",
                str(mixed_audio),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
    finally:
        if tmp_bgm and Path(tmp_bgm.name).exists():
            Path(tmp_bgm.name).unlink(missing_ok=True)
        if Path(tmp_sfx.name).exists():
            Path(tmp_sfx.name).unlink(missing_ok=True)

    # 4. Render 1080x1920 Real-Footage Cinema Short via Remotion
    props = {
        "durationSec": duration,
        "audioUrl": "mixed_audio.mp3",
        "hookHeadline": hook_headline,
        "brandTag": brand_tag,
        "scenes": synced_scenes,
        "captions": captions,
    }
    props_file = remotion_dir / "render_props.json"
    atomic_write_json(props_file, props, create_backup=False)

    cmd = [
        "npx",
        "remotion",
        "render",
        "src/index.ts",
        "MoneyTrapShort3D",
        str(output_mp4.resolve()),
        f"--props={props_file.resolve()}",
        f"--gl={gl_renderer}",
    ]
    logger.info("Rendering %.1fs Real-Footage HD Short via Remotion...", duration)
    subprocess.run(cmd, cwd=str(remotion_dir), check=True)
    meta = validate_rendered_video(output_mp4)
    logger.info("Validated Short: %.2fs, %.2f MB", meta["duration"], meta["size_bytes"] / (1024 * 1024))
    return output_mp4
