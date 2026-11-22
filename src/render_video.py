"""Render a Pro V3 1080x1920 Paper-Cutout 2D Motion Graphics Short with Guaranteed RED Captions, Dynamic Props, Warm BGM & Crisp SFX."""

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


def _sfx_whoosh(sr: int, dur: float = 0.24) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(101)
    smooth = np.convolve(rng.normal(0.0, 1.0, n).astype(np.float32), np.ones(13, dtype=np.float32) / 13.0, mode="same")
    env = np.sin(np.pi * (t / dur)) ** 1.8
    return smooth * env * 0.9


def _sfx_pop(sr: int, dur: float = 0.08) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    freq = 260.0 + 480.0 * np.exp(-36.0 * t)
    return np.sin(2.0 * np.pi * np.cumsum(freq) / float(sr)).astype(np.float32) * np.exp(-30.0 * t)


def _sfx_cash_ding(sr: int, dur: float = 0.38) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    sig = 0.55 * np.sin(2.0 * np.pi * 1567.98 * t) + 0.35 * np.sin(2.0 * np.pi * 2093.0 * t)
    return sig.astype(np.float32) * np.exp(-8.5 * t)


def _sfx_alert_sting(sr: int, dur: float = 0.28) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    pulse = np.where((t < 0.09) | ((t >= 0.13) & (t < 0.22)), 1.0, 0.0).astype(np.float32)
    return (np.sin(2.0 * np.pi * 660.0 * t) * 0.65).astype(np.float32) * pulse * np.exp(-5.0 * t)


def _sfx_success_chime(sr: int, dur: float = 0.48) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    c1 = np.sin(2.0 * np.pi * 523.25 * t) * np.exp(-6.5 * t)
    c2 = np.where(t > 0.09, np.sin(2.0 * np.pi * 659.25 * (t - 0.09)) * np.exp(-6.5 * np.maximum(0.0, t - 0.09)), 0.0)
    c3 = np.where(t > 0.18, np.sin(2.0 * np.pi * 783.99 * (t - 0.18)) * np.exp(-5.5 * np.maximum(0.0, t - 0.18)), 0.0)
    return (0.4 * c1 + 0.4 * c2 + 0.5 * c3).astype(np.float32)


def synthesize_sfx_track(
    duration: float, scenes: list[dict[str, Any]], captions: list[dict[str, Any]], out_wav: Path, sr: int = 22050
) -> Path:
    n = int((duration + 1.0) * sr)
    buf = np.zeros(n, dtype=np.float32)
    whoosh, pop, cash, alert, chime = _sfx_whoosh(sr), _sfx_pop(sr), _sfx_cash_ding(sr), _sfx_alert_sting(sr), _sfx_success_chime(sr)

    _add_sfx_clip(buf, 0.03, pop, sr, gain=0.55)
    scene_len = duration / float(max(1, len(scenes)))
    for idx, sc in enumerate(scenes):
        t_sc = idx * scene_len
        if idx > 0:
            _add_sfx_clip(buf, max(0.0, t_sc - 0.07), whoosh, sr, gain=0.55)
        vis = sc.get("visual", "")
        if vis in ("dynamic_bars", "fee_receipt", "money_drain"):
            _add_sfx_clip(buf, t_sc + 0.14, cash, sr, gain=0.38)
        elif vis in ("alarm_clock", "real_brain", "phone_trap"):
            _add_sfx_clip(buf, t_sc + 0.12, alert, sr, gain=0.30)
        elif vis == "hero_shield":
            _add_sfx_clip(buf, t_sc + 0.12, chime, sr, gain=0.45)

    for i, cap in enumerate(captions):
        if i > 0 and i % 3 == 0:
            _add_sfx_clip(buf, float(cap["start"]), pop, sr, gain=0.18)

    pcm = (np.clip(buf, -0.95, 0.95) * 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def synthesize_warm_groove_bgm(duration: float, out_wav: Path, sr: int = 22050) -> Path:
    """Warm, low-pass filtered documentary/mystery sub-bass + muted pluck groove (zero harsh beeps)."""
    n = int((duration + 1.0) * sr)
    t = np.linspace(0.0, n / float(sr), n, endpoint=False, dtype=np.float32)
    beat = 60.0 / 108.0
    bar = beat * 4.0
    chords = [
        (110.0, [220.0, 261.63, 329.63]),
        (87.31, [174.61, 220.0, 261.63]),
        (98.00, [196.0, 246.94, 293.66]),
        (82.41, [164.81, 246.94, 329.63]),
    ]
    c_idx = (t / bar).astype(np.int32) % len(chords)
    b_pos = (t % beat) / beat
    sub = np.zeros(n, dtype=np.float32)
    pluck = np.zeros(n, dtype=np.float32)
    for ci, (bf, notes) in enumerate(chords):
        m = c_idx == ci
        if np.any(m):
            tm = t[m]
            sub[m] = 0.45 * np.sin(2.0 * np.pi * bf * tm) * np.exp(-3.8 * ((tm % beat) / beat))
            p_sig = sum(0.18 * np.sin(2.0 * np.pi * f * tm) for f in notes)
            pluck[m] = p_sig * np.exp(-6.5 * ((tm % (beat * 0.5)) / (beat * 0.5)))

    mix = sub + pluck * 0.65
    # Warm low-pass smoothing so it sits softly behind voiceover
    mix = np.convolve(mix, np.ones(7, dtype=np.float32) / 7.0, mode="same")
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


def make_paper_bg(width: int, height: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int], seed: int) -> Image.Image:
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    base = np.repeat(np.array(top_rgb, dtype=np.float32)[None, None, :] * (1.0 - y) + np.array(bot_rgb, dtype=np.float32)[None, None, :] * y, width, axis=1)
    rng = np.random.default_rng(seed)
    grain = np.repeat(np.repeat(rng.normal(0.0, 5.2, (height // 2, width // 2, 1)).astype(np.float32), 2, axis=0), 2, axis=1)
    stripes = np.sin(np.linspace(0.0, 14.0 * math.pi, width, dtype=np.float32)[None, :, None]) * 4.0
    return Image.fromarray(np.clip(base + grain + stripes, 0, 255).astype(np.uint8), mode="RGB")


def _cutout_rect(draw: ImageDraw.ImageDraw, box: list[int], radius: int, fill: tuple[int, int, int], border: int = 8) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle([x0 + 8, y0 + 12, x1 + 8, y1 + 12], radius=radius, fill=(28, 23, 19))
    draw.rounded_rectangle([x0 - border, y0 - border, x1 + border, y1 + border], radius=radius + border // 2, fill=(248, 245, 238))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill)


def _draw_detailed_puppet(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    t: float,
    energy: float,
    shirt_rgb: tuple[int, int, int],
    scale: float = 1.25,
    expression: str = "explain",
) -> None:
    step_t = math.floor(t * 8.0) / 8.0
    bob = int(math.sin(step_t * 5.5) * 9 * scale)
    wig = int(math.cos(step_t * 7.0) * 3 * scale)
    white = (248, 245, 238)
    skin = (212, 158, 114)
    brass = (234, 179, 8)
    brass_rim = (140, 96, 10)
    dark = (36, 28, 24)

    def pin(px: int, py: int) -> None:
        r = max(5, int(7 * scale))
        draw.ellipse([px - r, py - r, px + r, py + r], fill=brass, outline=brass_rim, width=2)

    hip_y = cy + int(115 * scale) + bob
    leg_w, leg_h = int(36 * scale), int(145 * scale)
    for side in (-1, 1):
        lx = cx + side * int(42 * scale) + wig
        _cutout_rect(draw, [lx - leg_w // 2, hip_y, lx + leg_w // 2, hip_y + leg_h], 10, (51, 65, 85), border=6)
        pin(lx, hip_y + int(18 * scale))
        _cutout_rect(draw, [lx - int(32 * scale), hip_y + leg_h - 10, lx + int(34 * scale), hip_y + leg_h + int(28 * scale)], 12, (115, 68, 38), border=6)

    tw, th = int(156 * scale), int(188 * scale)
    tx0, ty0 = cx - tw // 2 + wig, hip_y - th + int(14 * scale)
    _cutout_rect(draw, [tx0, ty0, tx0 + tw, ty0 + th], 24, shirt_rgb, border=7)
    # Shirt collar + buttons for richer character detail
    draw.polygon([(cx + wig, ty0 + int(42 * scale)), (cx - int(28 * scale) + wig, ty0), (cx + int(28 * scale) + wig, ty0)], fill=white)
    for bi in range(3):
        by = ty0 + int((62 + bi * 28) * scale)
        draw.ellipse([cx - 4 + wig, by - 4, cx + 4 + wig, by + 4], fill=white)

    arm_wave = int(math.sin(step_t * 6.5) * 26 * scale)
    for side in (-1, 1):
        sx = cx + side * (tw // 2 - int(6 * scale)) + wig
        sy = ty0 + int(30 * scale)
        ex = sx + side * int(62 * scale)
        ey = sy + (int(-38 * scale) + arm_wave * side if expression == "shock" else int(46 * scale) + (arm_wave if side == 1 else -arm_wave // 2))
        draw.line([sx, sy, ex, ey], fill=white, width=int(36 * scale))
        draw.line([sx, sy, ex, ey], fill=skin, width=int(24 * scale))
        draw.ellipse([ex - int(18 * scale), ey - int(18 * scale), ex + int(18 * scale), ey + int(18 * scale)], fill=white)
        draw.ellipse([ex - int(13 * scale), ey - int(13 * scale), ex + int(13 * scale), ey + int(13 * scale)], fill=skin)
        pin(sx, sy)

    nx0, ny0 = cx - int(18 * scale) + wig, ty0 - int(32 * scale)
    _cutout_rect(draw, [nx0, ny0, nx0 + int(36 * scale), ty0 + int(10 * scale)], 8, skin, border=5)
    pin(cx + wig, ny0 + int(16 * scale))

    hr = int(88 * scale)
    hx, hy = cx + wig, ny0 - hr + int(14 * scale)
    # Ears
    for side in (-1, 1):
        ex = hx + side * (hr - 2)
        draw.ellipse([ex - 18, hy - 18, ex + 18, hy + 18], fill=white)
        draw.ellipse([ex - 12, hy - 12, ex + 12, hy + 12], fill=skin)
    draw.ellipse([hx - hr + 8, hy - hr + 12, hx + hr + 8, hy + hr + 12], fill=(28, 23, 19))
    draw.ellipse([hx - hr - 8, hy - hr - 8, hx + hr + 8, hy + hr + 8], fill=white)
    draw.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=skin)
    # Hair + tuft spikes
    draw.pieslice([hx - hr - 2, hy - hr - 6, hx + hr + 2, hy + int(14 * scale)], start=190, end=350, fill=dark)
    draw.polygon([(hx - 20, hy - hr + 6), (hx - 4, hy - hr - 28), (hx + 16, hy - hr + 6)], fill=dark)

    ey = hy - int(8 * scale)
    ex_off = int(28 * scale)
    blink = (int(t * 10) % 37) == 0
    # Expressive eyebrows
    brow_tilt = 8 if expression in ("angry", "greedy") else (-6 if expression == "shock" else 0)
    draw.line([hx - ex_off - 16, ey - 26 - brow_tilt, hx - ex_off + 14, ey - 26 + brow_tilt], fill=dark, width=6)
    draw.line([hx + ex_off - 14, ey - 26 + brow_tilt, hx + ex_off + 16, ey - 26 - brow_tilt], fill=dark, width=6)

    if expression == "greedy":
        for side in (-1, 1):
            ex = hx + side * ex_off
            draw.ellipse([ex - 15, ey - 15, ex + 15, ey + 15], fill=(250, 204, 21), outline=dark, width=3)
            draw.ellipse([ex - 4, ey - 4, ex + 4, ey + 4], fill=(255, 255, 255))
    elif blink:
        draw.line([hx - ex_off - 12, ey, hx - ex_off + 12, ey], fill=dark, width=5)
        draw.line([hx + ex_off - 12, ey, hx + ex_off + 12, ey], fill=dark, width=5)
    else:
        for side in (-1, 1):
            ex = hx + side * ex_off
            draw.ellipse([ex - 12, ey - 12, ex + 12, ey + 12], fill=(255, 255, 255), outline=dark, width=3)
            draw.ellipse([ex - 5, ey - 5, ex + 5, ey + 5], fill=dark)

    my = hy + int(34 * scale)
    mh = int(8 + energy * 24 * scale)
    mw = int(24 * scale)
    draw.rounded_rectangle([hx - mw, my - mh // 2, hx + mw, my + mh // 2], radius=10, fill=(102, 34, 30), outline=dark, width=3)


def draw_torn_paper_karaoke(
    draw: ImageDraw.ImageDraw, cap: dict[str, Any] | None, t: float, width: int, y_center: int, font_cap: ImageFont.ImageFont
) -> None:
    if not cap:
        return
    words = cap.get("words") or [{"word": w, "start": cap["start"], "end": cap["end"]} for w in cap["text"].split()]
    if not words:
        return

    age = max(0.0, t - float(cap["start"]))
    yc = y_center + int(max(0.0, 1.0 - age / 0.14) * 18)

    for fsz in (76, 66, 56, 48):
        font_cap = load_font(fsz)
        space_w = draw.textbbox((0, 0), " ", font=font_cap)[2]
        word_boxes, total_w, max_h = [], 0, 0
        for idx, wobj in enumerate(words):
            wtxt = str(wobj["word"]).upper()
            wb = draw.textbbox((0, 0), wtxt, font=font_cap)
            ww, wh = wb[2] - wb[0], wb[3] - wb[1]
            word_boxes.append((wtxt, wobj, ww, wh))
            total_w += ww + (space_w if idx < len(words) - 1 else 0)
            max_h = max(max_h, wh)
        if total_w <= width - 170:
            break

    pad_x, pad_y = 44, 28
    x0 = max(36, (width - (total_w + 2 * pad_x)) // 2)
    x1 = min(width - 36, x0 + total_w + 2 * pad_x)
    y0, y1 = yc - max_h // 2 - pad_y, yc + max_h // 2 + pad_y

    step_t = int(t * 6)
    pts = (
        [(x, y0 + (((x * 13 + step_t * 7) % 7) - 3)) for x in range(x0, x1 + 1, 24)]
        + [(x1 + (((y * 11 + step_t * 5) % 7) - 3), y) for y in range(y0, y1 + 1, 22)]
        + [(x, y1 + (((x * 17 + step_t * 3) % 7) - 3)) for x in range(x1, x0 - 1, -24)]
        + [(x0 + (((y * 19 + step_t * 11) % 7) - 3), y) for y in range(y1, y0 - 1, -22)]
    )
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
        draw.text((cur_x, ty), wtxt, font=font_cap, fill=(220, 38, 38) if i == active_idx else (30, 24, 20))
        cur_x += ww + space_w


def draw_scene_v3(
    draw: ImageDraw.ImageDraw,
    scene: dict[str, Any],
    width: int,
    height: int,
    t: float,
    local_p: float,
    energy: float,
    font_sm: ImageFont.ImageFont,
    font_md: ImageFont.ImageFont,
    font_lg: ImageFont.ImageFont,
) -> None:
    visual = scene.get("visual", "puppet_hook")
    callout = scene.get("callout", "")
    items = scene.get("items") or []
    cx, cy = width // 2, 860
    ease = min(1.0, local_p * 3.5)
    step_t = math.floor(t * 8.0) / 8.0
    white, red, gold, dark = (248, 245, 238), (220, 38, 38), (234, 179, 8), (30, 24, 20)

    # Lowered warm craft-paper horizon (y=1200) so upper 63% is rich full-scale animation + lower holds crisp captions
    draw.rectangle([0, 1200, width, height], fill=(154, 114, 68))
    draw.line([0, 1200, width, 1200], fill=white, width=8)
    # Subtle craft grass tufts along horizon
    for gx in range(70, width, 165):
        draw.polygon([(gx, 1200), (gx + 10, 1172), (gx + 22, 1200)], fill=(122, 148, 72))

    if visual == "puppet_hook":
        _draw_detailed_puppet(draw, cx - 140, cy + 55, t, energy, shirt_rgb=(217, 119, 6), scale=1.28, expression="explain")
        ty = cy - 110 + int(math.sin(step_t * 4.5) * 14)
        _cutout_rect(draw, [cx + 80, ty - 105, cx + 355, ty + 105], 26, red)
        draw.text((cx + 170, ty - 52), "$?", font=load_font(92), fill=white)

    elif visual == "dynamic_bars":
        # Dynamic topic-specific 3 bars (NEVER hardcoded popcorn!)
        defaults = [("BASE", "$100"), ("HIDDEN FEE", "+$30"), ("FINAL", "$130")]
        bar_data = []
        for i in range(3):
            if i < len(items) and isinstance(items[i], (list, tuple)) and len(items[i]) >= 2:
                bar_data.append((str(items[i][0]).upper()[:10], str(items[i][1])[:8]))
            else:
                bar_data.append(defaults[i])
        heights = [220, 360, 440]
        colors = [(100, 116, 139), red, gold]
        base_y = 1185
        bw, gap = 225, 58
        sx = cx - (3 * bw + 2 * gap) // 2
        for i, ((lbl, val), th, col) in enumerate(zip(bar_data, heights, colors)):
            bh = int(th * ease)
            bx0, by0 = sx + i * (bw + gap), base_y - bh
            _cutout_rect(draw, [bx0, by0, bx0 + bw, base_y], 18, col)
            vb = draw.textbbox((0, 0), val, font=font_md)
            draw.text((bx0 + (bw - (vb[2] - vb[0])) // 2, by0 - 62), val, font=font_md, fill=dark)
            lb = draw.textbbox((0, 0), lbl, font=font_sm)
            draw.text((bx0 + (bw - (lb[2] - lb[0])) // 2, base_y + 18), lbl, font=font_sm, fill=white)

    elif visual == "fee_receipt":
        # Paper-cutout itemized bill / ticket breakdown with RED highlighted hidden fee!
        _cutout_rect(draw, [cx - 290, 420, cx + 290, 1135], 22, (252, 250, 245), border=10)
        draw.text((cx - 175, 455), "PRICE RECEIPT", font=font_md, fill=dark)
        draw.line([cx - 240, 520, cx + 240, 520], fill=(148, 163, 184), width=4)
        rows = items[:3] if len(items) >= 3 else [["BASE FARE", "$199"], ["HIDDEN FEE", "+$59"], ["YOU PAY", "$258"]]
        ry = 575
        for idx, r in enumerate(rows):
            rl = str(r[0]).upper()[:12] if isinstance(r, (list, tuple)) and len(r) > 0 else "ITEM"
            rv = str(r[1])[:9] if isinstance(r, (list, tuple)) and len(r) > 1 else "$0"
            if idx == 1:
                draw.rounded_rectangle([cx - 255, ry - 18, cx + 255, ry + 62], radius=14, fill=(254, 226, 226), outline=red, width=4)
            col = red if idx == 1 else dark
            draw.text((cx - 225, ry), rl, font=font_md, fill=col)
            vb = draw.textbbox((0, 0), rv, font=font_md)
            draw.text((cx + 225 - (vb[2] - vb[0]), ry), rv, font=font_md, fill=col)
            ry += 155

    elif visual == "real_brain":
        # Detailed 2D paper-cutout Brain (two bumpy hemispheres + neural sparks) above puppet
        _draw_detailed_puppet(draw, cx, cy + 125, t, energy, shirt_rgb=(21, 128, 61), scale=1.1, expression="greedy")
        p = int(math.sin(step_t * 6.0) * 10)
        bx, by = cx, 445
        for dx, dy, rx, ry in [(-85, 0, 105, 88), (85, 0, 105, 88), (-55, -52, 72, 60), (55, -52, 72, 60), (0, 20, 82, 68)]:
            draw.ellipse([bx + dx - rx - 8 - p, by + dy - ry - 8 - p, bx + dx + rx + 8 + p, by + dy + ry + 8 + p], fill=white)
        for dx, dy, rx, ry in [(-85, 0, 105, 88), (85, 0, 105, 88), (-55, -52, 72, 60), (55, -52, 72, 60), (0, 20, 82, 68)]:
            draw.ellipse([bx + dx - rx - p, by + dy - ry - p, bx + dx + rx + p, by + dy + ry + p], fill=(236, 72, 153))
        draw.line([bx, by - 95, bx, by + 85], fill=(157, 23, 77), width=6)
        # Flashing synapse sparks
        for sx, sy in [(bx - 90, by - 15), (bx + 80, by - 25), (bx + 25, by + 35)]:
            draw.ellipse([sx - 12, sy - 12, sx + 12, sy + 12], fill=gold, outline=white, width=3)

    elif visual == "money_drain":
        _draw_detailed_puppet(draw, cx - 230, cy + 65, t, energy, shirt_rgb=(37, 99, 235), scale=1.18, expression="shock")
        _cutout_rect(draw, [cx + 85, cy - 115, cx + 385, cy + 285], 28, (51, 65, 85))
        draw.ellipse([cx + 155, cy - 5, cx + 315, cy + 155], fill=gold, outline=white, width=6)
        draw.text((cx + 210, cy + 32), "$", font=load_font(74), fill=dark)
        for c in range(5):
            prog = (t * 0.9 + c * 0.2) % 1.0
            px = int((cx - 105) + prog * 235)
            py = int((cy - 20) - math.sin(prog * math.pi) * 185)
            _cutout_rect(draw, [px - 44, py - 26, px + 44, py + 26], 8, (34, 197, 94), border=5)
            draw.text((px - 12, py - 18), "$", font=font_sm, fill=white)

    elif visual == "alarm_clock":
        # Shaking twin-bell alarm clock with tick marks
        shake = int(math.sin(t * 28.0) * 10)
        ax, ay, rad = cx + shake, cy - 35, 205
        # Twin bells on top
        draw.ellipse([ax - 175, ay - 235, ax - 65, ay - 135], fill=red, outline=white, width=7)
        draw.ellipse([ax + 65, ay - 235, ax + 175, ay - 135], fill=red, outline=white, width=7)
        draw.ellipse([ax - rad - 10, ay - rad - 10, ax + rad + 10, ay + rad + 10], fill=white)
        draw.ellipse([ax - rad, ay - rad, ax + rad, ay + rad], fill=(250, 247, 240), outline=dark, width=12)
        for k in range(12):
            a = k * (math.pi / 6.0)
            draw.line([ax + int(math.cos(a) * 155), ay + int(math.sin(a) * 155), ax + int(math.cos(a) * 182), ay + int(math.sin(a) * 182)], fill=dark, width=6)
        ang = t * 6.5 - math.pi / 2
        draw.line([ax, ay, ax + int(math.cos(ang) * 145), ay + int(math.sin(ang) * 145)], fill=red, width=12)
        draw.ellipse([ax - 18, ay - 18, ax + 18, ay + 18], fill=gold)

    elif visual == "phone_trap":
        _cutout_rect(draw, [cx - 210, 445, cx + 210, 1110], 44, (30, 41, 59), border=10)
        pop = int(math.sin(step_t * 6.0) * 10)
        _cutout_rect(draw, [cx - 160, 540 + pop, cx + 160, 660 + pop], 18, gold, border=6)
        draw.text((cx - 125, 578 + pop), "FREE TRIAL!", font=font_sm, fill=dark)
        _cutout_rect(draw, [cx - 155, 760, cx + 155, 865], 18, (34, 197, 94), border=6)
        draw.text((cx - 110, 792), "ACCEPT NOW", font=font_sm, fill=white)
        draw.text((cx - 82, 1020), "tiny hidden fee...", font=load_font(22), fill=(148, 163, 184))

    else:  # hero_shield
        _draw_detailed_puppet(draw, cx - 155, cy + 65, t, energy, shirt_rgb=(15, 118, 110), scale=1.2, expression="explain")
        sx, sy = cx + 175, cy + 25
        sh = [(sx, sy - 175), (sx + 145, sy - 115), (sx + 120, sy + 65), (sx, sy + 175), (sx - 120, sy + 65), (sx - 145, sy - 115)]
        draw.polygon([(p[0] + 8, p[1] + 10) for p in sh], fill=(25, 22, 18))
        draw.polygon(sh, fill=(16, 185, 129), outline=white, width=10)
        draw.line([sx - 50, sy + 5, sx - 8, sy + 52], fill=white, width=15)
        draw.line([sx - 8, sy + 52, sx + 68, sy - 46], fill=white, width=15)

    # Dynamic scene callout stamp (shown after 2.5s hook banner clears — zero overlap!)
    if callout and t > 2.5:
        cb = draw.textbbox((0, 0), callout, font=font_sm)
        cw, ch = cb[2] - cb[0], cb[3] - cb[1]
        cx0 = (width - (cw + 48)) // 2
        _cutout_rect(draw, [cx0, 225, cx0 + cw + 48, 225 + ch + 22], 14, red, border=5)
        draw.text((cx0 + 24, 234), callout, font=font_sm, fill=white)


def apply_micro_zoom(img: Image.Image, zoom: float) -> Image.Image:
    if zoom <= 1.001:
        return img
    w, h = img.size
    cw, ch = int(w / zoom), int(h / zoom)
    return img.crop(((w - cw) // 2, (h - ch) // 2, (w - cw) // 2 + cw, (h - ch) // 2 + ch)).resize((w, h), Image.Resampling.BILINEAR)


def render_short_video(
    audio_path: Path,
    captions: list[dict[str, Any]],
    output_mp4: Path,
    badge_text: str,
    hook_headline: str,
    brand_tag: str,
    scenes: list[dict[str, Any]] | None = None,
    bgm_volume: float = 0.14,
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
            {"visual": "puppet_hook", "callout": "HIDDEN TRAP", "items": []},
            {"visual": "fee_receipt", "callout": "EXTRA FEE", "items": []},
            {"visual": "real_brain", "callout": "BRAIN BIAS", "items": []},
            {"visual": "money_drain", "callout": "MONEY DRAIN", "items": []},
            {"visual": "alarm_clock", "callout": "FAKE TIMER", "items": []},
            {"visual": "hero_shield", "callout": "BEAT IT", "items": []},
        ]

    bg_palettes = [
        make_paper_bg(width, height, (242, 212, 155), (218, 175, 108), seed=1),
        make_paper_bg(width, height, (235, 226, 205), (196, 179, 146), seed=2),
        make_paper_bg(width, height, (34, 48, 76), (22, 34, 54), seed=3),
    ]

    font_badge = load_font(30)
    font_hook = load_font(44)
    font_cap = load_font(78)
    font_sm = load_font(32)
    font_md = load_font(44)
    font_lg = load_font(56)

    repo_bgm = Path(__file__).resolve().parent.parent / "bgm.mp3"
    tmp_bgm = None
    if repo_bgm.exists():
        bgm_input = repo_bgm
    else:
        tmp_bgm = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_bgm.close()
        bgm_input = synthesize_warm_groove_bgm(duration, Path(tmp_bgm.name))

    tmp_sfx = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_sfx.close()
    sfx_input = synthesize_sfx_track(duration, scenes, captions, Path(tmp_sfx.name))

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
        "-i", str(audio_path),
        "-stream_loop", "-1", "-i", str(bgm_input),
        "-i", str(sfx_input),
        "-filter_complex",
        f"[1:a]volume=1.05[vo];[2:a]volume={bgm_volume}[bg];[3:a]volume=0.40[fx];[vo][bg][fx]amix=inputs=3:duration=first:dropout_transition=2[aout]",
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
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

            scene_img = bg_palettes[s_idx % len(bg_palettes)].copy()
            draw_scene_v3(
                ImageDraw.Draw(scene_img), cur_scene, width, height, t, local_p, energy, font_sm, font_md, font_lg
            )
            frame = apply_micro_zoom(scene_img, zoom=1.0 + local_p * 0.05)
            draw = ImageDraw.Draw(frame)

            # Top badge + progress dots
            b_str = badge_text.upper()
            bb = draw.textbbox((0, 0), b_str, font=font_badge)
            bw, bh = bb[2] - bb[0], bb[3] - bb[1]
            bx0 = (width - (bw + 56)) // 2
            _cutout_rect(draw, [bx0, 105, bx0 + bw + 56, 105 + bh + 22], 16, (30, 24, 20), border=5)
            draw.text((bx0 + 28, 114), b_str, font=font_badge, fill=(250, 204, 21))

            dot_gap = 24
            dx0 = (width - (len(scenes) - 1) * dot_gap) // 2
            for di in range(len(scenes)):
                dx = dx0 + di * dot_gap
                r = 7 if di == s_idx else 5
                draw.ellipse([dx - r, 185 - r, dx + r, 185 + r], fill=(220, 38, 38) if di <= s_idx else (248, 245, 238), outline=(30, 24, 20), width=2)

            # Opening 2.5s hook banner
            if t <= 2.5 and hook_headline:
                hy = 212
                for line in textwrap.wrap(hook_headline.upper(), width=24)[:2]:
                    lb = draw.textbbox((0, 0), line, font=font_hook)
                    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
                    hx0 = (width - (lw + 44)) // 2
                    _cutout_rect(draw, [hx0, hy, hx0 + lw + 44, hy + lh + 18], 12, (220, 38, 38), border=5)
                    draw.text((hx0 + 22, hy + 7), line, font=font_hook, fill=(255, 255, 255))
                    hy += lh + 26

            # Guaranteed Torn-Paper RED Karaoke Captions (prime safe zone y=1410)
            active_cap = None
            for cap in captions:
                if cap["start"] <= t <= cap["end"] + 0.16:
                    active_cap = cap
                    break
            draw_torn_paper_karaoke(draw, active_cap, t, width, y_center=1410, font_cap=font_cap)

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
