```python
"""Render a 1080x1920 Paper-Cutout 2D Motion Graphics YouTube Short with BGM, SFX, Hook Banner & Torn-Paper RED Captions."""

import math
import subprocess
import tempfile
import textwrap
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def extract_audio_envelope(audio_path: Path, fps: int) -> tuple[np.ndarray, float]:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp_wav:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(audio_path), "-ac", "1", "-ar", "16000", "-f", "wav", tmp_wav.name],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        with wave.open(tmp_wav.name, "rb") as wf:
            sr = wf.getframerate()
            n_frames = wf.getnframes()
            duration = n_frames / float(sr)
            raw = wf.readframes(n_frames)

    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    total_frames = max(1, int(math.ceil(duration * fps)))
    spf = max(1, int(sr / fps))
    env = np.zeros(total_frames, dtype=np.float32)
    for i in range(total_frames):
        s = i * spf
        e = min(len(samples), s + spf)
        if s < len(samples):
            chunk = samples[s:e]
            env[i] = float(np.sqrt(np.mean(chunk * chunk))) if len(chunk) else 0.0
    peak = float(np.max(env)) if len(env) else 1.0
    if peak > 1e-6:
        env = np.clip(env / peak, 0.0, 1.0)
    return env, duration


def _add_sfx_clip(buf: np.ndarray, start_sec: float, clip: np.ndarray, sr: int, gain: float = 1.0) -> None:
    idx = int(start_sec * sr)
    if idx < 0 or idx >= len(buf):
        return
    end = min(len(buf), idx + len(clip))
    buf[idx:end] += clip[: end - idx] * gain


def _sfx_whoosh(sr: int, dur: float = 0.28) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(101)
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    # Soft low-pass smoothing + rising/falling swoosh envelope
    kernel = np.ones(9, dtype=np.float32) / 9.0
    smooth = np.convolve(noise, kernel, mode="same")
    env = np.sin(np.pi * (t / dur)) ** 1.6
    sweep = np.sin(2.0 * np.pi * (160.0 + 420.0 * (t / dur)) * t) * 0.25
    return (smooth * 0.75 + sweep) * env


def _sfx_pop(sr: int, dur: float = 0.09) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    freq = 280.0 + 520.0 * np.exp(-32.0 * t)
    phase = 2.0 * np.pi * np.cumsum(freq) / float(sr)
    return np.sin(phase).astype(np.float32) * np.exp(-28.0 * t)


def _sfx_cash_ding(sr: int, dur: float = 0.45) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    sig = (
        0.55 * np.sin(2.0 * np.pi * 1567.98 * t)
        + 0.35 * np.sin(2.0 * np.pi * 2093.00 * t)
        + 0.15 * np.sin(2.0 * np.pi * 3135.96 * t)
    )
    return sig.astype(np.float32) * np.exp(-7.5 * t)


def _sfx_alert_sting(sr: int, dur: float = 0.32) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    pulse = np.where((t < 0.11) | ((t >= 0.15) & (t < 0.26)), 1.0, 0.0).astype(np.float32)
    sig = np.sin(2.0 * np.pi * 740.0 * t) * 0.6 + np.sin(2.0 * np.pi * 1110.0 * t) * 0.25
    return sig.astype(np.float32) * pulse * np.exp(-4.5 * t)


def _sfx_success_chime(sr: int, dur: float = 0.55) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    c1 = np.sin(2.0 * np.pi * 523.25 * t) * np.exp(-6.0 * t)
    c2 = np.where(t > 0.10, np.sin(2.0 * np.pi * 659.25 * (t - 0.10)) * np.exp(-6.0 * np.maximum(0.0, t - 0.10)), 0.0)
    c3 = np.where(t > 0.20, np.sin(2.0 * np.pi * 783.99 * (t - 0.20)) * np.exp(-5.0 * np.maximum(0.0, t - 0.20)), 0.0)
    return (0.4 * c1 + 0.4 * c2 + 0.5 * c3).astype(np.float32)


def synthesize_sfx_track(
    duration: float,
    scenes: list[dict[str, str]],
    captions: list[dict[str, Any]],
    out_wav: Path,
    sr: int = 22050,
) -> Path:
    """Build a synced SFX track: opening pop, scene-change whooshes, cash/alert/chime accents & caption pops."""
    n = int((duration + 1.0) * sr)
    buf = np.zeros(n, dtype=np.float32)

    whoosh = _sfx_whoosh(sr)
    pop = _sfx_pop(sr)
    cash = _sfx_cash_ding(sr)
    alert = _sfx_alert_sting(sr)
    chime = _sfx_success_chime(sr)

    # Opening hook pop
    _add_sfx_clip(buf, 0.04, pop, sr, gain=0.55)

    # Scene-change whoosh + niche-specific accent SFX
    num_scenes = max(1, len(scenes))
    scene_len = duration / float(num_scenes)
    for idx, sc in enumerate(scenes):
        t_sc = idx * scene_len
        if idx > 0:
            _add_sfx_clip(buf, max(0.0, t_sc - 0.08), whoosh, sr, gain=0.55)
        vis = sc.get("visual", "")
        if vis in ("price_bars", "money_drain"):
            _add_sfx_clip(buf, t_sc + 0.18, cash, sr, gain=0.42)
        elif vis in ("fake_timer", "brain_hack", "phone_trap"):
            _add_sfx_clip(buf, t_sc + 0.15, alert, sr, gain=0.35)
        elif vis == "trap_shield":
            _add_sfx_clip(buf, t_sc + 0.15, chime, sr, gain=0.48)

    # Subtle soft pop on every 2nd caption strip for rhythmic engagement
    for i, cap in enumerate(captions):
        if i > 0 and i % 2 == 0:
            _add_sfx_clip(buf, float(cap["start"]), pop, sr, gain=0.22)

    buf = np.clip(buf, -0.95, 0.95)
    pcm = (buf * 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def synthesize_engaging_bgm(duration: float, out_wav: Path, sr: int = 22050) -> Path:
    """Synthesize a clean, engaging 100% copyright-free intrigue/explainer lo-fi groove."""
    n = int((duration + 1.0) * sr)
    t = np.linspace(0.0, n / float(sr), n, endpoint=False, dtype=np.float32)
    bpm = 104.0
    beat_sec = 60.0 / bpm

    chords = [
        [220.0, 261.63, 329.63],  # Am
        [174.61, 220.0, 261.63],  # F
        [196.0, 246.94, 293.66],  # G
        [164.81, 246.94, 329.63],  # Em
    ]
    bar_sec = beat_sec * 4.0
    chord_idx = (t / bar_sec).astype(np.int32) % len(chords)
    beat_pos = (t % beat_sec) / beat_sec
    half_beat = (t % (beat_sec * 0.5)) / (beat_sec * 0.5)

    pad = np.zeros(n, dtype=np.float32)
    for ci, freqs in enumerate(chords):
        mask = chord_idx == ci
        if np.any(mask):
            tm = t[mask]
            sig = np.zeros_like(tm)
            for f in freqs:
                sig += 0.22 * np.sin(2.0 * np.pi * f * tm) + 0.06 * np.sin(4.0 * np.pi * f * tm)
            env = np.exp(-2.8 * ((tm % beat_sec) / beat_sec)) * 0.65 + 0.35
            pad[mask] = sig * env

    bass_freqs = np.array([110.0, 87.31, 98.0, 82.41], dtype=np.float32)[chord_idx]
    bass = 0.34 * np.sin(2.0 * np.pi * bass_freqs * t) * np.exp(-5.0 * beat_pos)

    rng = np.random.default_rng(42)
    tick = rng.normal(0.0, 1.0, n).astype(np.float32) * np.exp(-38.0 * half_beat) * 0.05

    mix = pad * 0.55 + bass * 0.55 + tick
    fade_n = min(n // 4, int(1.0 * sr))
    mix[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
    mix[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
    mix = np.clip(mix / max(1e-5, float(np.max(np.abs(mix)))) * 0.85, -1.0, 1.0)

    pcm = (mix * 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def make_paper_bg(width: int, height: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int], seed: int) -> Image.Image:
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    top = np.array(top_rgb, dtype=np.float32)[None, None, :]
    bot = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    base = np.repeat(top * (1.0 - y) + bot * y, width, axis=1)

    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, 5.5, (height // 2, width // 2, 1)).astype(np.float32)
    grain = np.repeat(np.repeat(grain, 2, axis=0), 2, axis=1)
    stripes = np.sin(np.linspace(0.0, 14.0 * math.pi, width, dtype=np.float32)[None, :, None]) * 4.5
    return Image.fromarray(np.clip(base + grain + stripes, 0, 255).astype(np.uint8), mode="RGB")


def _draw_cutout_rounded(
    draw: ImageDraw.ImageDraw,
    box: list[int],
    radius: int,
    fill: tuple[int, int, int],
    border: int = 8,
) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle([x0 + 8, y0 + 12, x1 + 8, y1 + 12], radius=radius, fill=(25, 22, 18))
    draw.rounded_rectangle([x0 - border, y0 - border, x1 + border, y1 + border], radius=radius + border // 2, fill=(248, 245, 238))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill)


def _draw_paper_puppet(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    t: float,
    energy: float,
    shirt_rgb: tuple[int, int, int],
    skin_rgb: tuple[int, int, int] = (206, 152, 108),
    scale: float = 1.0,
    expression: str = "explain",
) -> None:
    step_t = math.floor(t * 8.0) / 8.0
    bob = int(math.sin(step_t * 5.0) * 8 * scale)
    wig = int(math.cos(step_t * 7.0) * 3 * scale)
    white = (248, 245, 238)
    brass = (234, 179, 8)
    brass_rim = (146, 104, 12)
    shadow = (30, 25, 20)

    def brass_pin(px: int, py: int) -> None:
        pr = max(5, int(8 * scale))
        draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=brass, outline=brass_rim, width=2)

    hip_y = cy + int(115 * scale) + bob
    leg_w = int(34 * scale)
    leg_h = int(145 * scale)
    for side in (-1, 1):
        lx = cx + side * int(42 * scale) + wig
        _draw_cutout_rounded(draw, [lx - leg_w // 2, hip_y, lx + leg_w // 2, hip_y + leg_h], 10, (55, 65, 81), border=6)
        brass_pin(lx, hip_y + int(18 * scale))
        _draw_cutout_rounded(draw, [lx - int(30 * scale), hip_y + leg_h - 10, lx + int(34 * scale), hip_y + leg_h + int(28 * scale)], 12, (120, 72, 42), border=6)

    tw, th = int(150 * scale), int(185 * scale)
    tx0, ty0 = cx - tw // 2 + wig, hip_y - th + int(14 * scale)
    _draw_cutout_rounded(draw, [tx0, ty0, tx0 + tw, ty0 + th], 22, shirt_rgb, border=7)

    arm_wave = int(math.sin(step_t * 6.0) * 24 * scale)
    for side in (-1, 1):
        sx = cx + side * (tw // 2 - int(6 * scale)) + wig
        sy = ty0 + int(30 * scale)
        ex = sx + side * int(58 * scale)
        ey = sy + (int(-35 * scale) + arm_wave * side if expression == "shock" else int(48 * scale) + (arm_wave if side == 1 else -arm_wave // 2))
        draw.line([sx, sy, ex, ey], fill=white, width=int(36 * scale))
        draw.line([sx, sy, ex, ey], fill=skin_rgb, width=int(24 * scale))
        draw.ellipse([ex - int(18 * scale), ey - int(18 * scale), ex + int(18 * scale), ey + int(18 * scale)], fill=white)
        draw.ellipse([ex - int(13 * scale), ey - int(13 * scale), ex + int(13 * scale), ey + int(13 * scale)], fill=skin_rgb)
        brass_pin(sx, sy)

    nx0, ny0 = cx - int(18 * scale) + wig, ty0 - int(32 * scale)
    _draw_cutout_rounded(draw, [nx0, ny0, nx0 + int(36 * scale), ty0 + int(10 * scale)], 8, skin_rgb, border=5)
    brass_pin(cx + wig, ny0 + int(16 * scale))

    hr = int(86 * scale)
    hx, hy = cx + wig, ny0 - hr + int(14 * scale)
    draw.ellipse([hx - hr + 8, hy - hr + 12, hx + hr + 8, hy + hr + 12], fill=shadow)
    draw.ellipse([hx - hr - 8, hy - hr - 8, hx + hr + 8, hy + hr + 8], fill=white)
    draw.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=skin_rgb)
    draw.pieslice([hx - hr - 2, hy - hr - 6, hx + hr + 2, hy + int(15 * scale)], start=190, end=350, fill=(38, 30, 26))

    ey = hy - int(8 * scale)
    ex_off = int(28 * scale)
    blink = (int(t * 10) % 39) == 0
    if expression == "greedy":
        for side in (-1, 1):
            ex = hx + side * ex_off
            draw.ellipse([ex - 14, ey - 14, ex + 14, ey + 14], fill=(250, 204, 21), outline=(38, 30, 26), width=3)
            draw.ellipse([ex - 4, ey - 4, ex + 4, ey + 4], fill=(255, 255, 255))
        draw.line([hx - ex_off - 14, ey - 22, hx - ex_off + 10, ey - 14], fill=(38, 30, 26), width=5)
        draw.line([hx + ex_off - 10, ey - 14, hx + ex_off + 14, ey - 22], fill=(38, 30, 26), width=5)
    elif blink:
        draw.line([hx - ex_off - 10, ey, hx - ex_off + 10, ey], fill=(38, 30, 26), width=5)
        draw.line([hx + ex_off - 10, ey, hx + ex_off + 10, ey], fill=(38, 30, 26), width=5)
    else:
        for side in (-1, 1):
            ex = hx + side * ex_off
            draw.ellipse([ex - 11, ey - 11, ex + 11, ey + 11], fill=(255, 255, 255), outline=(38, 30, 26), width=3)
            draw.ellipse([ex - 5, ey - 5, ex + 5, ey + 5], fill=(28, 25, 23))

    my = hy + int(34 * scale)
    mh = int(6 + energy * 22 * scale)
    mw = int(22 * scale)
    draw.rounded_rectangle([hx - mw, my - mh // 2, hx + mw, my + mh // 2], radius=8, fill=(92, 32, 28), outline=(38, 30, 26), width=3)


def draw_torn_paper_karaoke(
    draw: ImageDraw.ImageDraw,
    cap: dict[str, Any] | None,
    t: float,
    width: int,
    y_center: int,
    font_cap: ImageFont.ImageFont,
) -> None:
    if not cap:
        return
    words = cap.get("words") or [{"word": w, "start": cap["start"], "end": cap["end"]} for w in cap["text"].split()]
    if not words:
        return

    # Subtle spring bounce-in during first 0.14s of each caption strip
    age = max(0.0, t - float(cap["start"]))
    bounce = int(max(0.0, 1.0 - age / 0.14) * 18)
    yc = y_center + bounce

    space_w = draw.textbbox((0, 0), " ", font=font_cap)[2]
    word_boxes = []
    total_w = 0
    max_h = 0
    for idx, wobj in enumerate(words):
        wtxt = str(wobj["word"]).upper()
        wb = draw.textbbox((0, 0), wtxt, font=font_cap)
        ww, wh = wb[2] - wb[0], wb[3] - wb[1]
        word_boxes.append((wtxt, wobj, ww, wh))
        total_w += ww + (space_w if idx < len(words) - 1 else 0)
        max_h = max(max_h, wh)

    pad_x, pad_y = 42, 26
    x0 = max(36, (width - (total_w + 2 * pad_x)) // 2)
    x1 = min(width - 36, x0 + total_w + 2 * pad_x)
    y0 = yc - max_h // 2 - pad_y
    y1 = yc + max_h // 2 + pad_y

    step_t = int(t * 6)
    pts = []
    for x in range(x0, x1 + 1, 24):
        pts.append((x, y0 + (((x * 13 + step_t * 7) % 7) - 3)))
    for y in range(y0, y1 + 1, 22):
        pts.append((x1 + (((y * 11 + step_t * 5) % 7) - 3), y))
    for x in range(x1, x0 - 1, -24):
        pts.append((x, y1 + (((x * 17 + step_t * 3) % 7) - 3)))
    for y in range(y1, y0 - 1, -22):
        pts.append((x0 + (((y * 19 + step_t * 11) % 7) - 3), y))

    draw.polygon([(px + 6, py + 10) for px, py in pts], fill=(24, 20, 16))
    draw.polygon(pts, fill=(250, 247, 240))

    active_idx = 0
    for i, (_, wobj, _, _) in enumerate(word_boxes):
        if wobj["start"] <= t <= wobj["end"] + 0.15:
            active_idx = i
            break
        if t > wobj["end"]:
            active_idx = i

    cur_x = (width - total_w) // 2
    ty = yc - max_h // 2 - 4
    for i, (wtxt, _, ww, _) in enumerate(word_boxes):
        col = (220, 38, 38) if i == active_idx else (30, 24, 20)
        draw.text((cur_x, ty), wtxt, font=font_cap, fill=col)
        cur_x += ww + space_w


def draw_papercut_scene(
    draw: ImageDraw.ImageDraw,
    visual: str,
    width: int,
    height: int,
    t: float,
    local_p: float,
    energy: float,
    font_sm: ImageFont.ImageFont,
    font_md: ImageFont.ImageFont,
) -> None:
    cx = width // 2
    cy = 790
    ease = min(1.0, local_p * 3.0)
    step_t = math.floor(t * 8.0) / 8.0
    white = (248, 245, 238)
    red = (220, 38, 38)
    gold = (234, 179, 8)
    dark = (30, 24, 20)

    draw.rectangle([0, 1080, width, height], fill=(168, 128, 76))
    draw.line([0, 1080, width, 1080], fill=white, width=8)

    if visual == "stick_think":
        draw.ellipse([width - 260, 180, width - 90, 350], fill=(245, 238, 210), outline=white, width=6)
        _draw_paper_puppet(draw, cx - 120, cy + 40, t, energy, shirt_rgb=(217, 119, 6), scale=1.2, expression="explain")
        tag_y = cy - 120 + int(math.sin(step_t * 4.0) * 14)
        _draw_cutout_rounded(draw, [cx + 90, tag_y - 95, cx + 310, tag_y + 95], 24, red)
        draw.text((cx + 155, tag_y - 45), "$?", font=load_font(84), fill=white)

    elif visual == "price_bars":
        bars = [("SMALL", "$4", 180, (120, 113, 108)), ("MEDIUM", "$7", 330, red), ("LARGE", "$7.50", 390, gold)]
        base_y = 1065
        bw, gap = 210, 60
        sx = cx - (3 * bw + 2 * gap) // 2
        for i, (lbl, price, th, col) in enumerate(bars):
            bh = int(th * ease)
            bx0 = sx + i * (bw + gap)
            by0 = base_y - bh
            _draw_cutout_rounded(draw, [bx0, by0, bx0 + bw, base_y], 18, col)
            pb = draw.textbbox((0, 0), price, font=font_md)
            draw.text((bx0 + (bw - (pb[2] - pb[0])) // 2, by0 - 62), price, font=font_md, fill=dark)
            lb = draw.textbbox((0, 0), lbl, font=font_sm)
            draw.text((bx0 + (bw - (lb[2] - lb[0])) // 2, base_y + 22), lbl, font=font_sm, fill=white)
        ay = base_y - int(330 * ease) - 125 + int(math.sin(step_t * 6.0) * 12)
        mx = sx + bw + gap + bw // 2
        _draw_cutout_rounded(draw, [mx - 88, ay - 30, mx + 88, ay + 30], 12, red, border=5)
        draw.text((mx - 58, ay - 18), "TRAP!", font=font_sm, fill=white)

    elif visual == "money_drain":
        _draw_paper_puppet(draw, cx - 230, cy + 50, t, energy, shirt_rgb=(37, 99, 235), scale=1.08, expression="shock")
        _draw_cutout_rounded(draw, [cx + 95, cy - 110, cx + 365, cy + 250], 26, (51, 65, 85))
        draw.ellipse([cx + 155, cy - 15, cx + 305, cy + 135], fill=gold, outline=white, width=6)
        draw.text((cx + 205, cy + 22), "$", font=load_font(68), fill=dark)
        for c in range(5):
            prog = (t * 0.85 + c * 0.2) % 1.0
            px = int((cx - 110) + prog * 235)
            py = int((cy - 30) - math.sin(prog * math.pi) * 175)
            _draw_cutout_rounded(draw, [px - 42, py - 24, px + 42, py + 24], 8, (34, 197, 94), border=5)
            draw.text((px - 12, py - 18), "$", font=font_sm, fill=white)

    elif visual == "brain_hack":
        _draw_paper_puppet(draw, cx, cy + 120, t, energy, shirt_rgb=(21, 128, 61), scale=1.05, expression="greedy")
        pulse = int(math.sin(step_t * 6.0) * 10)
        _draw_cutout_rounded(draw, [cx - 210 - pulse, 285 - pulse, cx + 210 + pulse, 450 + pulse], 65, (236, 72, 153))
        draw.text((cx - 135, 345), "BRAIN HACK", font=font_md, fill=white)

    elif visual == "fake_timer":
        rad = 195
        draw.ellipse([cx - rad - 10, cy - rad - 10, cx + rad + 10, cy + rad + 10], fill=white)
        draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(250, 247, 240), outline=dark, width=10)
        ang = step_t * 5.0 - math.pi / 2
        draw.line([cx, cy, cx + int(math.cos(ang) * 145), cy + int(math.sin(ang) * 145)], fill=red, width=12)
        draw.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=gold)
        _draw_cutout_rounded(draw, [cx - 200, cy + 230, cx + 200, cy + 310], 16, red, border=7)
        draw.text((cx - 148, cy + 248), "ONLY 2 LEFT!", font=font_md, fill=white)

    elif visual == "phone_trap":
        _draw_cutout_rounded(draw, [cx - 190, 420, cx + 190, 1020], 42, (30, 41, 59), border=10)
        pop = int(math.sin(step_t * 6.0) * 10)
        _draw_cutout_rounded(draw, [cx - 145, 510 + pop, cx + 145, 620 + pop], 18, gold, border=6)
        draw.text((cx - 115, 545 + pop), "FREE TRIAL!", font=font_sm, fill=dark)
        _draw_cutout_rounded(draw, [cx - 140, 720, cx + 140, 815], 18, (34, 197, 94), border=6)
        draw.text((cx - 102, 750), "START NOW", font=font_sm, fill=white)
        draw.text((cx - 72, 945), "cancel hidden...", font=load_font(22), fill=(148, 163, 184))

    elif visual == "graph_spike":
        _draw_cutout_rounded(draw, [110, 440, width - 110, 1020], 26, (250, 247, 240), border=10)
        gx0, gy0, gx1, gy1 = 170, 520, width - 170, 960
        draw.line([gx0, gy1, gx1, gy1], fill=dark, width=6)
        draw.line([gx0, gy0, gx0, gy1], fill=dark, width=6)
        pts = []
        steps = 20
        for i in range(max(2, int(steps * ease)) + 1):
            frac = i / float(steps)
            pts.append((int(gx0 + frac * (gx1 - gx0)), int(gy1 - (frac ** 2.1) * (gy1 - gy0 - 30))))
        draw.line(pts, fill=red, width=12)
        lx, ly = pts[-1]
        draw.ellipse([lx - 22, ly - 22, lx + 22, ly + 22], fill=gold, outline=dark, width=5)

    else:
        _draw_paper_puppet(draw, cx - 150, cy + 50, t, energy, shirt_rgb=(15, 118, 110), scale=1.1, expression="explain")
        sx, sy = cx + 165, cy + 20
        sh = [(sx, sy - 160), (sx + 135, sy - 105), (sx + 110, sy + 60), (sx, sy + 160), (sx - 110, sy + 60), (sx - 135, sy - 105)]
        draw.polygon([(p[0] + 8, p[1] + 10) for p in sh], fill=(25, 22, 18))
        draw.polygon(sh, fill=(16, 185, 129), outline=white, width=10)
        draw.line([sx - 48, sy + 5, sx - 8, sy + 48], fill=white, width=14)
        draw.line([sx - 8, sy + 48, sx + 62, sy - 42], fill=white, width=14)


def apply_micro_zoom(img: Image.Image, zoom: float) -> Image.Image:
    if zoom <= 1.001:
        return img
    w, h = img.size
    cw, ch = int(w / zoom), int(h / zoom)
    left = (w - cw) // 2
    top = (h - ch) // 2
    return img.crop((left, top, left + cw, top + ch)).resize((w, h), Image.Resampling.BILINEAR)


def render_short_video(
    audio_path: Path,
    captions: list[dict[str, Any]],
    output_mp4: Path,
    badge_text: str,
    hook_headline: str,
    brand_tag: str,
    scenes: list[dict[str, str]] | None = None,
    bgm_volume: float = 0.16,
    width: int = 1080,
    height: int = 1920,
    fps: int = 24,
    **kwargs: Any,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    envelope, duration = extract_audio_envelope(audio_path, fps=fps)
    total_frames = len(envelope)

    if not scenes:
        scenes = [
            {"visual": "stick_think", "label": "THE HIDDEN HOOK"},
            {"visual": "price_bars", "label": "DECOY PRICING"},
            {"visual": "brain_hack", "label": "BRAIN PSYCHOLOGY"},
            {"visual": "money_drain", "label": "MONEY DRAIN"},
            {"visual": "phone_trap", "label": "DARK PATTERNS"},
            {"visual": "trap_shield", "label": "HOW TO BEAT IT"},
        ]

    bg_palettes = [
        make_paper_bg(width, height, (242, 212, 155), (218, 175, 108), seed=1),
        make_paper_bg(width, height, (235, 226, 205), (196, 179, 146), seed=2),
        make_paper_bg(width, height, (34, 48, 76), (22, 34, 54), seed=3),
    ]

    font_badge = load_font(30)
    font_hook = load_font(42)
    font_cap = load_font(76)
    font_sm = load_font(32)
    font_md = load_font(44)

    repo_bgm = Path(__file__).resolve().parent.parent / "bgm.mp3"
    tmp_bgm = None
    if repo_bgm.exists():
        bgm_input = repo_bgm
    else:
        tmp_bgm = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_bgm.close()
        bgm_input = synthesize_engaging_bgm(duration, Path(tmp_bgm.name))

    tmp_sfx = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_sfx.close()
    sfx_input = synthesize_sfx_track(duration, scenes, captions, Path(tmp_sfx.name))

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-i",
        str(audio_path),
        "-stream_loop",
        "-1",
        "-i",
        str(bgm_input),
        "-i",
        str(sfx_input),
        "-filter_complex",
        (
            f"[1:a]volume=1.0[vo];"
            f"[2:a]volume={bgm_volume}[bg];"
            f"[3:a]volume=0.42[fx];"
            f"[vo][bg][fx]amix=inputs=3:duration=first:dropout_transition=2[aout]"
        ),
        "-map",
        "0:v:0",
        "-map",
        "[aout]",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    try:
        for idx in range(total_frames):
            t = idx / float(fps)
            energy = float(envelope[idx])
            progress = min(1.0, (idx + 1) / float(total_frames))

            scene_f = progress * len(scenes)
            s_idx = min(len(scenes) - 1, int(scene_f))
            local_p = scene_f - s_idx
            cur_scene = scenes[s_idx]

            # 1. Draw scene & apply subtle Ken Burns micro-zoom (1.00 -> 1.045) for constant visual motion
            scene_img = bg_palettes[s_idx % len(bg_palettes)].copy()
            s_draw = ImageDraw.Draw(scene_img)
            draw_papercut_scene(
                draw=s_draw,
                visual=cur_scene.get("visual", "stick_think"),
                width=width,
                height=height,
                t=t,
                local_p=local_p,
                energy=energy,
                font_sm=font_sm,
                font_md=font_md,
            )
            frame = apply_micro_zoom(scene_img, zoom=1.0 + local_p * 0.045)
            draw = ImageDraw.Draw(frame)

            # 2. Top craft-sticker badge + 6-dot story progress indicator
            b_str = badge_text.upper()
            bb = draw.textbbox((0, 0), b_str, font=font_badge)
            bw, bh = bb[2] - bb[0], bb[3] - bb[1]
            bx0 = (width - (bw + 56)) // 2
            _draw_cutout_rounded(draw, [bx0, 110, bx0 + bw + 56, 110 + bh + 24], 16, (30, 24, 20), border=5)
            draw.text((bx0 + 28, 120), b_str, font=font_badge, fill=(250, 204, 21))

            # Story progress dots (open-loop retention cue)
            dot_gap = 28
            dots_w = (len(scenes) - 1) * dot_gap
            dx0 = (width - dots_w) // 2
            for di in range(len(scenes)):
                dx = dx0 + di * dot_gap
                col = (220, 38, 38) if di <= s_idx else (248, 245, 238)
                rad = 7 if di == s_idx else 5
                draw.ellipse([dx - rad, 192 - rad, dx + rad, 192 + rad], fill=col, outline=(30, 24, 20), width=2)

            # 3. Pattern-interrupt 2.5-second Opening Hook Banner (stops mute scrollers!)
            if t <= 2.6 and hook_headline:
                h_lines = textwrap.wrap(hook_headline.upper(), width=24)[:2]
                hy = 230
                for line in h_lines:
                    lb = draw.textbbox((0, 0), line, font=font_hook)
                    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
                    hx0 = (width - (lw + 44)) // 2
                    _draw_cutout_rounded(draw, [hx0, hy, hx0 + lw + 44, hy + lh + 20], 12, (220, 38, 38), border=5)
                    draw.text((hx0 + 22, hy + 8), line, font=font_hook, fill=(255, 255, 255))
                    hy += lh + 32

            # 4. Torn-paper RED karaoke captions with spring bounce-in
            active_cap = None
            for cap in captions:
                if cap["start"] <= t <= cap["end"] + 0.14:
                    active_cap = cap
                    break
            draw_torn_paper_karaoke(draw, active_cap, t, width, y_center=1365, font_cap=font_cap)

            # 5. Top progress bar
            draw.rectangle([0, 0, int(width * progress), 10], fill=(220, 38, 38))

            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        if tmp_bgm and Path(tmp_bgm.name).exists():
            Path(tmp_bgm.name).unlink(missing_ok=True)
        if tmp_sfx and Path(tmp_sfx.name).exists():
            Path(tmp_sfx.name).unlink(missing_ok=True)

    stderr_bytes = proc.stderr.read() if proc.stderr else b""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed ({ret}): {stderr_bytes.decode('utf-8', errors='ignore')}")
    return output_mp4
```
