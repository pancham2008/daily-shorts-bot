"""Render a 1080x1920 3D WebGL Short via Remotion + Three.js (--gl=swangle) with sidechain BGM, twist drop & per-scene SFX."""

from __future__ import annotations

import json
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

from src.utils import atomic_write_json, get_logger

logger = get_logger("render_3d")


def _probe_duration(audio_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
        ],
        text=True,
    ).strip()
    return max(3.0, float(out))


def sync_scenes_to_sentences(
    scenes: list[dict[str, Any]],
    captions: list[dict[str, Any]],
    duration: float,
) -> list[dict[str, Any]]:
    """Align scene cut timestamps to nearest sentence-ending caption boundaries."""
    n = max(1, len(scenes))
    sentence_ends = [
        float(c["end"])
        for c in captions
        if c.get("ends_sentence") or str(c.get("text", "")).strip().endswith((".", "!", "?"))
    ]
    sentence_ends = sorted(set(t for t in sentence_ends if 0.8 < t < duration - 0.6))

    cuts: list[float] = [0.0]
    for i in range(1, n):
        target = (duration * i) / float(n)
        prev_cut = cuts[-1]
        best = target
        if sentence_ends:
            nearby = [s for s in sentence_ends if prev_cut + 1.4 <= s <= duration - 1.2 and abs(s - target) <= 2.4]
            if nearby:
                best = min(nearby, key=lambda s: abs(s - target))
        cuts.append(round(best, 3))
    cuts.append(round(duration, 3))

    synced: list[dict[str, Any]] = []
    for i, sc in enumerate(scenes):
        copy_sc = dict(sc)
        copy_sc["startSec"] = cuts[i]
        copy_sc["endSec"] = cuts[i + 1]
        synced.append(copy_sc)
    return synced


def _add_sfx(buf: np.ndarray, start_sec: float, clip: np.ndarray, sr: int, gain: float) -> None:
    idx = int(start_sec * sr)
    if 0 <= idx < len(buf):
        end = min(len(buf), idx + len(clip))
        buf[idx:end] += clip[: end - idx] * gain


def build_sfx_wav(duration: float, scenes: list[dict[str, Any]], out_wav: Path, sr: int = 22050) -> Path:
    """Synthesize legally clean procedural SFX (whoosh, UI pop, cash ding, stamp thud, alert ping, uplift chime)."""
    n = int((duration + 1.0) * sr)
    buf = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(2026)

    # 1. Soft air whoosh (transitions)
    wn = int(sr * 0.22)
    wt = np.linspace(0.0, 0.22, wn, endpoint=False, dtype=np.float32)
    whoosh = np.convolve(
        rng.normal(0.0, 1.0, wn).astype(np.float32),
        np.ones(15, dtype=np.float32) / 15.0,
        mode="same",
    ) * (np.sin(np.pi * wt / 0.22) ** 1.8)

    # 2. Crisp UI pop (hook entrance)
    pn = int(sr * 0.07)
    pt = np.linspace(0.0, 0.07, pn, endpoint=False, dtype=np.float32)
    pop = np.sin(2.0 * np.pi * np.cumsum(260.0 + 480.0 * np.exp(-38.0 * pt)) / float(sr)).astype(np.float32) * np.exp(-30.0 * pt)

    # 3. Metallic cash ding (money/price scenes only)
    cn = int(sr * 0.34)
    ct = np.linspace(0.0, 0.34, cn, endpoint=False, dtype=np.float32)
    cash = (0.55 * np.sin(2.0 * np.pi * 1567.98 * ct) + 0.35 * np.sin(2.0 * np.pi * 2093.0 * ct)).astype(np.float32) * np.exp(-9.5 * ct)

    # 4. Heavy rubber-stamp / padlock thud
    tn = int(sr * 0.18)
    tt = np.linspace(0.0, 0.18, tn, endpoint=False, dtype=np.float32)
    thud = np.sin(2.0 * np.pi * np.cumsum(135.0 * np.exp(-16.0 * tt) + 42.0) / float(sr)).astype(np.float32) * np.exp(-18.0 * tt)

    # 5. Digital alert ping (phone_trap / alarm_clock)
    an = int(sr * 0.20)
    at = np.linspace(0.0, 0.20, an, endpoint=False, dtype=np.float32)
    alert_ping = (0.5 * np.sin(2.0 * np.pi * 987.77 * at) + 0.4 * np.sin(2.0 * np.pi * 1318.5 * at)).astype(np.float32) * np.exp(-14.0 * at)

    # 6. Warm uplifting chime (hero_shield / cta_finale)
    rn = int(sr * 0.42)
    rt = np.linspace(0.0, 0.42, rn, endpoint=False, dtype=np.float32)
    chime = (
        0.4 * np.sin(2.0 * np.pi * 523.25 * rt)
        + 0.35 * np.sin(2.0 * np.pi * 659.25 * rt)
        + 0.3 * np.sin(2.0 * np.pi * 783.99 * rt)
    ).astype(np.float32) * np.exp(-6.5 * rt)

    # Subtle room-tone ambience bed (-38 dB equivalent)
    ambience = np.convolve(
        rng.normal(0.0, 0.008, n).astype(np.float32),
        np.ones(25, dtype=np.float32) / 25.0,
        mode="same",
    )
    buf += ambience

    _add_sfx(buf, 0.03, pop, sr, 0.52)

    for i, sc in enumerate(scenes):
        ts = float(sc.get("startSec", i * (duration / max(1, len(scenes)))))
        vis = sc.get("visual", "")
        if i > 0:
            _add_sfx(buf, max(0.0, ts - 0.07), whoosh, sr, 0.48)

        if vis in ("dynamic_bars", "fee_receipt", "money_drain", "year_stack"):
            _add_sfx(buf, ts + 0.12, cash, sr, 0.30)
        elif vis in ("contract_stamp", "digital_lock"):
            _add_sfx(buf, ts + 0.22, thud, sr, 0.65)
        elif vis in ("phone_trap", "alarm_clock"):
            _add_sfx(buf, ts + 0.12, alert_ping, sr, 0.32)
        elif vis in ("hero_shield", "cta_finale"):
            _add_sfx(buf, ts + 0.10, chime, sr, 0.36)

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
    """Synthesize legally original royalty-free investigative synth bed with 0.35s dramatic silence drop."""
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
    """Verify rendered MP4 exists, has non-trivial size, valid video+audio streams, and Shorts-compatible duration."""
    if not video_path.exists():
        raise FileNotFoundError(f"Rendered video missing: {video_path}")
    size_bytes = video_path.stat().st_size
    if size_bytes < 50_000:
        raise ValueError(f"Rendered video is too small ({size_bytes} bytes) — likely corrupt.")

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
        raise ValueError(f"Rendered Short duration out of bounds: {duration:.2f}s (expected 5-60s).")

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
    public_dir.mkdir(parents=True, exist_ok=True)

    duration = _probe_duration(audio_path)
    raw_scenes = scenes or [{"visual": "puppet_hook", "env": "city_night", "items": []}]
    synced_scenes = sync_scenes_to_sentences(raw_scenes, captions, duration)
    twist_drop_sec = float(synced_scenes[2]["startSec"]) if len(synced_scenes) >= 4 else None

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
    logger.info("Rendering %.1fs 1080x1920 3D WebGL Short via Remotion + Three.js (--gl=%s)...", duration, gl_renderer)
    subprocess.run(cmd, cwd=str(remotion_dir), check=True)
    meta = validate_rendered_video(output_mp4)
    logger.info("Validated rendered Short: %.2fs, %.2f MB", meta["duration"], meta["size_bytes"] / (1024 * 1024))
    return output_mp4
