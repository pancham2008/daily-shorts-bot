"""Render a 1080x1920 3D Motion Graphics Short using Remotion + Three.js (TypeScript) with Sidechain-Ducked BGM & SFX."""

import json
import math
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np


def _probe_duration(audio_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
        ],
        text=True,
    ).strip()
    return max(3.0, float(out))


def _add_sfx(buf: np.ndarray, start_sec: float, clip: np.ndarray, sr: int, gain: float) -> None:
    idx = int(start_sec * sr)
    if 0 <= idx < len(buf):
        end = min(len(buf), idx + len(clip))
        buf[idx:end] += clip[: end - idx] * gain


def _build_sfx_wav(duration: float, scenes: list[dict[str, Any]], out_wav: Path, sr: int = 22050) -> Path:
    n = int((duration + 1.0) * sr)
    buf = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(77)

    # Soft whoosh + crisp pop + cash ding
    wn = int(sr * 0.22)
    wt = np.linspace(0.0, 0.22, wn, endpoint=False, dtype=np.float32)
    whoosh = np.convolve(rng.normal(0.0, 1.0, wn).astype(np.float32), np.ones(15, dtype=np.float32) / 15.0, mode="same") * (np.sin(np.pi * wt / 0.22) ** 1.8)

    pn = int(sr * 0.07)
    pt = np.linspace(0.0, 0.07, pn, endpoint=False, dtype=np.float32)
    pop = np.sin(2.0 * np.pi * np.cumsum(240.0 + 460.0 * np.exp(-38.0 * pt)) / float(sr)).astype(np.float32) * np.exp(-32.0 * pt)

    cn = int(sr * 0.35)
    ct = np.linspace(0.0, 0.35, cn, endpoint=False, dtype=np.float32)
    cash = (0.55 * np.sin(2.0 * np.pi * 1567.98 * ct) + 0.35 * np.sin(2.0 * np.pi * 2093.0 * ct)).astype(np.float32) * np.exp(-9.0 * ct)

    _add_sfx(buf, 0.03, pop, sr, 0.50)
    sc_len = duration / float(max(1, len(scenes)))
    for i, sc in enumerate(scenes):
        ts = i * sc_len
        if i > 0:
            _add_sfx(buf, max(0.0, ts - 0.07), whoosh, sr, 0.55)
        if sc.get("visual") in ("dynamic_bars", "fee_receipt", "money_drain"):
            _add_sfx(buf, ts + 0.12, cash, sr, 0.35)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((np.clip(buf, -0.95, 0.95) * 32767).astype(np.int16).tobytes())
    return out_wav


def _build_warm_bgm_wav(duration: float, out_wav: Path, sr: int = 22050) -> Path:
    n = int((duration + 1.0) * sr)
    t = np.linspace(0.0, n / float(sr), n, endpoint=False, dtype=np.float32)
    beat = 60.0 / 94.0
    chords = [(73.42, [220.0, 261.63, 329.63]), (65.41, [196.0, 246.94, 293.66]), (58.27, [174.61, 220.0, 261.63]), (61.74, [164.81, 220.0, 293.66])]
    c_idx = (t / (beat * 4.0)).astype(np.int32) % len(chords)
    sub, pad = np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    for ci, (bf, notes) in enumerate(chords):
        m = c_idx == ci
        if np.any(m):
            tm = t[m]
            sub[m] = 0.50 * np.sin(2.0 * np.pi * bf * tm) * np.exp(-2.4 * ((tm % (beat * 2.0)) / (beat * 2.0)))
            pad[m] = sum(0.16 * np.sin(2.0 * np.pi * f * tm) for f in notes) * (0.7 + 0.3 * np.sin(np.pi * tm))
    mix = np.convolve(sub + pad * 0.55, np.ones(11, dtype=np.float32) / 11.0, mode="same")
    fade = min(n // 4, int(1.0 * sr))
    mix[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    mix[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    mix = np.clip(mix / max(1e-5, float(np.max(np.abs(mix)))) * 0.85, -1.0, 1.0)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())
    return out_wav


def render_short_video(
    audio_path: Path,
    captions: list[dict[str, Any]],
    output_mp4: Path,
    badge_text: str,
    hook_headline: str,
    brand_tag: str,
    scenes: list[dict[str, Any]] | None = None,
    bgm_volume: float = 0.16,
    **kwargs: Any,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    repo_root = Path(__file__).resolve().parent.parent
    remotion_dir = repo_root / "remotion"
    public_dir = remotion_dir / "public"
    public_dir.mkdir(parents=True, exist_ok=True)

    duration = _probe_duration(audio_path)
    safe_scenes = scenes or [{"visual": "puppet_hook", "env": "city_night", "items": []}]

    # 1. Mix Voice + Sidechain-Ducked BGM + SFX into remotion/public/mixed_audio.mp3
    repo_bgm = repo_root / "bgm.mp3"
    tmp_bgm = None
    if repo_bgm.exists():
        bgm_in = repo_bgm
    else:
        tmp_bgm = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_bgm.close()
        bgm_in = _build_warm_bgm_wav(duration, Path(tmp_bgm.name))

    tmp_sfx = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_sfx.close()
    sfx_in = _build_sfx_wav(duration, safe_scenes, Path(tmp_sfx.name))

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

    # 2. Write props JSON and invoke Remotion + Three.js 3D renderer
    props = {
        "durationSec": duration,
        "audioUrl": "mixed_audio.mp3",
        "hookHeadline": hook_headline,
        "brandTag": brand_tag,
        "scenes": safe_scenes,
        "captions": captions,
    }
    props_file = remotion_dir / "render_props.json"
    props_file.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")

    cmd = [
        "npx",
        "remotion",
        "render",
        "src/index.ts",
        "MoneyTrapShort3D",
        str(output_mp4.resolve()),
        f"--props={props_file.resolve()}",
        "--gl=swiftshader",
    ]
    print(f"      [Remotion 3D] Rendering {duration:.1f}s 3D WebGL Short via Three.js...")
    subprocess.run(cmd, cwd=str(remotion_dir), check=True)
    return output_mp4
