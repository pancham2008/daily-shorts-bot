"""Render a Pro V4 Cinema Paper-Cutout 2D Short: Rich Lived-In Worlds, Smooth Camera Pan/Zoom, Zero UI Clutter, Torn-Paper RED Captions & Sidechain-Ducked BGM+SFX."""

import math
import subprocess
import tempfile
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
    if 0 <= idx < len(buf):
        end = min(len(buf), idx + len(clip))
        buf[idx:end] += clip[: end - idx] * gain


def _sfx_paper_whoosh(sr: int, dur: float = 0.22) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(77)
    smooth = np.convolve(rng.normal(0.0, 1.0, n).astype(np.float32), np.ones(15, dtype=np.float32) / 15.0, mode="same")
    return smooth * (np.sin(np.pi * (t / dur)) ** 1.8) * 0.95


def _sfx_pop(sr: int, dur: float = 0.07) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    freq = 240.0 + 460.0 * np.exp(-38.0 * t)
    return np.sin(2.0 * np.pi * np.cumsum(freq) / float(sr)).astype(np.float32) * np.exp(-32.0 * t)


def _sfx_cash_ding(sr: int, dur: float = 0.36) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    return (0.55 * np.sin(2.0 * np.pi * 1567.98 * t) + 0.35 * np.sin(2.0 * np.pi * 2093.0 * t)).astype(np.float32) * np.exp(-9.0 * t)


def _sfx_tension_thump(sr: int, dur: float = 0.26) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    freq = 125.0 * np.exp(-6.0 * t) + 42.0
    return np.sin(2.0 * np.pi * np.cumsum(freq) / float(sr)).astype(np.float32) * np.exp(-7.0 * t)


def _sfx_success_chime(sr: int, dur: float = 0.45) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    c1 = np.sin(2.0 * np.pi * 523.25 * t) * np.exp(-7.0 * t)
    c2 = np.where(t > 0.09, np.sin(2.0 * np.pi * 659.25 * (t - 0.09)) * np.exp(-7.0 * np.maximum(0.0, t - 0.09)), 0.0)
    c3 = np.where(t > 0.18, np.sin(2.0 * np.pi * 783.99 * (t - 0.18)) * np.exp(-6.0 * np.maximum(0.0, t - 0.18)), 0.0)
    return (0.4 * c1 + 0.4 * c2 + 0.5 * c3).astype(np.float32)


def synthesize_sfx_track(duration: float, scenes: list[dict[str, Any]], out_wav: Path, sr: int = 22050) -> Path:
    n = int((duration + 1.0) * sr)
    buf = np.zeros(n, dtype=np.float32)
    whoosh, pop, cash, thump, chime = _sfx_paper_whoosh(sr), _sfx_pop(sr), _sfx_cash_ding(sr), _sfx_tension_thump(sr), _sfx_success_chime(sr)

    _add_sfx_clip(buf, 0.03, pop, sr, gain=0.50)
    scene_len = duration / float(max(1, len(scenes)))
    for idx, sc in enumerate(scenes):
        t_sc = idx * scene_len
        if idx > 0:
            _add_sfx_clip(buf, max(0.0, t_sc - 0.07), whoosh, sr, gain=0.58)
        vis = sc.get("visual", "")
        if vis in ("dynamic_bars", "fee_receipt", "money_drain"):
            _add_sfx_clip(buf, t_sc + 0.14, cash, sr, gain=0.35)
        elif vis in ("alarm_clock", "real_brain", "phone_trap"):
            _add_sfx_clip(buf, t_sc + 0.10, thump, sr, gain=0.55)
        elif vis == "hero_shield":
            _add_sfx_clip(buf, t_sc + 0.12, chime, sr, gain=0.45)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((np.clip(buf, -0.95, 0.95) * 32767).astype(np.int16).tobytes())
    return out_wav


def synthesize_warm_lofi_bgm(duration: float, out_wav: Path, sr: int = 22050) -> Path:
    """Warm, deep documentary lo-fi pad + soft bass groove (smooth low-pass, never beepy)."""
    n = int((duration + 1.0) * sr)
    t = np.linspace(0.0, n / float(sr), n, endpoint=False, dtype=np.float32)
    beat = 60.0 / 94.0
    bar = beat * 4.0
    chords = [
        (73.42, [220.0, 261.63, 329.63]),
        (65.41, [196.0, 246.94, 293.66]),
        (58.27, [174.61, 220.0, 261.63]),
        (61.74, [164.81, 220.0, 293.66]),
    ]
    c_idx = (t / bar).astype(np.int32) % len(chords)
    sub = np.zeros(n, dtype=np.float32)
    pad = np.zeros(n, dtype=np.float32)
    for ci, (bf, notes) in enumerate(chords):
        m = c_idx == ci
        if np.any(m):
            tm = t[m]
            sub[m] = 0.50 * np.sin(2.0 * np.pi * bf * tm) * np.exp(-2.4 * ((tm % (beat * 2.0)) / (beat * 2.0)))
            pad[m] = sum(0.16 * np.sin(2.0 * np.pi * f * tm) for f in notes) * (0.7 + 0.3 * np.sin(2.0 * np.pi * 0.5 * tm))

    mix = np.convolve(sub + pad * 0.55, np.ones(11, dtype=np.float32) / 11.0, mode="same")
    fade = min(n // 4, int(1.0 * sr))
    mix[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    mix[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    mix = np.clip(mix / max(1e-5, float(np.max(np.abs(mix)))) * 0.85, -1.0, 1.0)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())
    return out_wav


def _paper_texture_canvas(w: int, h: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int], seed: int) -> Image.Image:
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    base = np.repeat(np.array(top_rgb, dtype=np.float32)[None, None, :] * (1.0 - y) + np.array(bot_rgb, dtype=np.float32)[None, None, :] * y, w, axis=1)
    rng = np.random.default_rng(seed)
    grain = np.repeat(np.repeat(rng.normal(0.0, 5.0, (h // 2, w // 2, 1)).astype(np.float32), 2, axis=0), 2, axis=1)
    stripes = np.sin(np.linspace(0.0, 16.0 * math.pi, w, dtype=np.float32)[None, :, None]) * 3.8
    return Image.fromarray(np.clip(base + grain + stripes, 0, 255).astype(np.uint8), mode="RGB")


def _cutout_rect(draw: ImageDraw.ImageDraw, box: list[int], radius: int, fill: tuple[int, int, int], border: int = 8) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle([x0 + 8, y0 + 12, x1 + 8, y1 + 12], radius=radius, fill=(28, 22, 18))
    draw.rounded_rectangle([x0 - border, y0 - border, x1 + border, y1 + border], radius=radius + border // 2, fill=(248, 245, 238))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill)


def build_environment_backdrop(env_name: str, w: int, h: int) -> Image.Image:
    """Build a rich, lived-in oversized paper-cutout world (1320x2200) so the virtual camera can smoothly pan & zoom."""
    white = (248, 245, 238)
    if env_name == "apartment":
        img = _paper_texture_canvas(w, h, (242, 228, 198), (222, 200, 162), seed=11)
        d = ImageDraw.Draw(img)
        # Warm wooden wall door on left
        _cutout_rect(d, [45, 260, 290, 1340], 10, (166, 124, 82), border=7)
        d.ellipse([230, 820, 260, 850], fill=(234, 179, 8))
        # Wall shelf with colorful paper books & potted plant
        _cutout_rect(d, [355, 365, 625, 392], 6, (180, 136, 92), border=5)
        for bx, bh, col in [(375, 95, (59, 130, 246)), (418, 110, (239, 68, 68)), (462, 88, (16, 185, 129))]:
            d.rectangle([bx, 360 - bh, bx + 34, 360], fill=col, outline=white, width=3)
        # Potted plant
        d.polygon([(535, 360), (595, 360), (585, 305), (545, 305)], fill=(217, 119, 6), outline=white, width=3)
        d.ellipse([530, 245, 570, 310], fill=(74, 154, 78))
        d.ellipse([562, 250, 602, 312], fill=(54, 134, 62))
        # Large window showing soft blue sky & distant city towers
        _cutout_rect(d, [710, 120, 1250, 810], 14, (176, 198, 220), border=10)
        d.rectangle([760, 370, 910, 810], fill=(120, 138, 160))
        d.rectangle([975, 280, 1185, 810], fill=(96, 114, 138))
        for wy in range(340, 760, 65):
            d.rectangle([1015, wy, 1050, wy + 34], fill=(245, 228, 165))
            d.rectangle([1095, wy, 1130, wy + 34], fill=(245, 228, 165))
        d.line([980, 120, 980, 810], fill=white, width=14)
        d.line([710, 470, 1250, 470], fill=white, width=14)
        # Warm floor lamp
        d.line([335, 760, 335, 1320], fill=(71, 85, 105), width=10)
        d.polygon([(275, 760), (395, 760), (370, 650), (300, 650)], fill=(250, 244, 224), outline=white, width=5)
        # Cozy blue paper sofa behind character
        _cutout_rect(d, [410, 945, 1220, 1320], 34, (78, 106, 146), border=9)
        # Warm rust floor rug
        d.rectangle([0, 1320, w, h], fill=(156, 86, 56))
        d.line([0, 1320, w, 1320], fill=white, width=8)
        return img

    if env_name == "store":
        img = _paper_texture_canvas(w, h, (244, 220, 174), (218, 184, 130), seed=22)
        d = ImageDraw.Draw(img)
        # Hanging warm retail pendant lamps
        for lx in (320, 660, 1000):
            d.line([lx, 0, lx, 220], fill=(55, 48, 42), width=6)
            d.pieslice([lx - 75, 190, lx + 75, 310], start=180, end=360, fill=(234, 179, 8), outline=white, width=5)
        # Retail aisle shelves in midground with colorful product boxes & red sale tags
        for sy in (520, 840, 1140):
            _cutout_rect(d, [80, sy, w - 80, sy + 28], 6, (132, 92, 54), border=5)
            for bx in range(130, w - 180, 155):
                col = [(220, 38, 38), (37, 99, 235), (217, 119, 6), (22, 163, 74)][(bx + sy) % 4]
                d.rounded_rectangle([bx, sy - 118, bx + 95, sy - 4], radius=10, fill=col, outline=white, width=4)
                d.rectangle([bx + 15, sy + 4, bx + 78, sy + 36], fill=(250, 247, 240), outline=(220, 38, 38), width=3)
        # Warm tile floor
        d.rectangle([0, 1320, w, h], fill=(152, 118, 76))
        d.line([0, 1320, w, 1320], fill=white, width=8)
        return img

    # city_night
    img = _paper_texture_canvas(w, h, (24, 38, 66), (14, 24, 44), seed=33)
    d = ImageDraw.Draw(img)
    # Glowing paper cutout moon + soft halo
    d.ellipse([930, 150, 1170, 390], fill=(38, 56, 92))
    d.ellipse([975, 195, 1125, 345], fill=(248, 242, 214), outline=white, width=5)
    # Twinkling paper stars
    for sx, sy, sr in [(190, 220, 9), (410, 150, 7), (640, 260, 11), (820, 180, 8), (280, 420, 7), (1180, 440, 9)]:
        d.polygon([(sx, sy - sr), (sx + sr // 2, sy), (sx, sy + sr), (sx - sr // 2, sy)], fill=(250, 247, 230))
    # Corporate city skyline paper cutouts
    for bx, bw, bh, col in [(60, 180, 520, (34, 52, 84)), (270, 210, 680, (28, 44, 72)), (520, 190, 560, (38, 58, 92)), (760, 230, 720, (26, 40, 68)), (1030, 220, 590, (34, 52, 84))]:
        by0 = 1320 - bh
        d.rectangle([bx - 5, by0 - 5, bx + bw + 5, 1320], fill=(210, 218, 230))
        d.rectangle([bx, by0, bx + bw, 1320], fill=col)
        for wy in range(by0 + 40, 1260, 75):
            for wx in range(bx + 28, bx + bw - 35, 58):
                if (wx + wy) % 3 != 0:
                    d.rectangle([wx, wy, wx + 28, wy + 38], fill=(245, 215, 125))
    # Night street ground
    d.rectangle([0, 1320, w, h], fill=(32, 46, 56))
    d.line([0, 1320, w, 1320], fill=white, width=8)
    return img


def _draw_puppet(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, t: float, energy: float, shirt_rgb: tuple[int, int, int], scale: float = 1.32, expression: str = "explain"
) -> None:
    step_t = math.floor(t * 8.0) / 8.0
    bob = int(math.sin(step_t * 5.5) * 10 * scale)
    wig = int(math.cos(step_t * 7.0) * 3 * scale)
    white, skin, brass, brass_rim, dark = (248, 245, 238), (214, 160, 116), (234, 179, 8), (140, 96, 10), (36, 28, 24)

    def pin(px: int, py: int) -> None:
        r = max(5, int(7 * scale))
        draw.ellipse([px - r, py - r, px + r, py + r], fill=brass, outline=brass_rim, width=2)

    hip_y = cy + int(115 * scale) + bob
    leg_w, leg_h = int(36 * scale), int(148 * scale)
    for side in (-1, 1):
        lx = cx + side * int(42 * scale) + wig
        _cutout_rect(draw, [lx - leg_w // 2, hip_y, lx + leg_w // 2, hip_y + leg_h], 10, (51, 65, 85), border=6)
        pin(lx, hip_y + int(18 * scale))
        _cutout_rect(draw, [lx - int(32 * scale), hip_y + leg_h - 10, lx + int(34 * scale), hip_y + leg_h + int(28 * scale)], 12, (115, 68, 38), border=6)

    tw, th = int(158 * scale), int(190 * scale)
    tx0, ty0 = cx - tw // 2 + wig, hip_y - th + int(14 * scale)
    _cutout_rect(draw, [tx0, ty0, tx0 + tw, ty0 + th], 24, shirt_rgb, border=7)
    draw.polygon([(cx + wig, ty0 + int(42 * scale)), (cx - int(28 * scale) + wig, ty0), (cx + int(28 * scale) + wig, ty0)], fill=white)
    for bi in range(3):
        by = ty0 + int((64 + bi * 28) * scale)
        draw.ellipse([cx - 4 + wig, by - 4, cx + 4 + wig, by + 4], fill=white)

    arm_wave = int(math.sin(step_t * 6.5) * 26 * scale)
    for side in (-1, 1):
        sx, sy = cx + side * (tw // 2 - int(6 * scale)) + wig, ty0 + int(30 * scale)
        ex = sx + side * int(64 * scale)
        ey = sy + (int(-40 * scale) + arm_wave * side if expression == "shock" else int(46 * scale) + (arm_wave if side == 1 else -arm_wave // 2))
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
    for side in (-1, 1):
        ex = hx + side * (hr - 2)
        draw.ellipse([ex - 18, hy - 18, ex + 18, hy + 18], fill=white)
        draw.ellipse([ex - 12, hy - 12, ex + 12, hy + 12], fill=skin)
    draw.ellipse([hx - hr + 8, hy - hr + 12, hx + hr + 8, hy + hr + 12], fill=(28, 23, 19))
    draw.ellipse([hx - hr - 8, hy - hr - 8, hx + hr + 8, hy + hr + 8], fill=white)
    draw.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=skin)
    draw.pieslice([hx - hr - 2, hy - hr - 6, hx + hr + 2, hy + int(14 * scale)], start=190, end=350, fill=dark)
    draw.polygon([(hx - 22, hy - hr + 6), (hx - 4, hy - hr - 30), (hx + 18, hy - hr + 6)], fill=dark)

    ey, ex_off = hy - int(8 * scale), int(28 * scale)
    blink = (int(t * 10) % 37) == 0
    tilt = 8 if expression in ("angry", "greedy") else (-6 if expression == "shock" else 0)
    draw.line([hx - ex_off - 16, ey - 26 - tilt, hx - ex_off + 14, ey - 26 + tilt], fill=dark, width=6)
    draw.line([hx + ex_off - 14, ey - 26 + tilt, hx + ex_off + 16, ey - 26 - tilt], fill=dark, width=6)

    if expression == "greedy":
        for side in (-1, 1):
            ex = hx + side * ex_off
            draw.ellipse([ex - 16, ey - 16, ex + 16, ey + 16], fill=(250, 204, 21), outline=dark, width=3)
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
    mh, mw = int(8 + energy * 24 * scale), int(24 * scale)
    draw.rounded_rectangle([hx - mw, my - mh // 2, hx + mw, my + mh // 2], radius=10, fill=(102, 34, 30), outline=dark, width=3)


def draw_foreground_scene(
    draw: ImageDraw.ImageDraw,
    scene: dict[str, Any],
    w: int,
    h: int,
    t: float,
    local_p: float,
    energy: float,
    is_dark_env: bool,
    font_sm: ImageFont.ImageFont,
    font_md: ImageFont.ImageFont,
) -> None:
    visual = scene.get("visual", "puppet_hook")
    items = scene.get("items") or []
    cx, cy = w // 2, 955
    ease = min(1.0, local_p * 3.5)
    step_t = math.floor(t * 8.0) / 8.0
    white, red, gold, dark = (248, 245, 238), (220, 38, 38), (234, 179, 8), (30, 24, 20)
    # Auto-contrast text color (fixes dark text on dark navy sky!)
    val_col = white if is_dark_env else dark

    if visual == "puppet_hook":
        _draw_puppet(draw, cx - 155, cy + 50, t, energy, shirt_rgb=(217, 119, 6), scale=1.35, expression="explain")
        ty = cy - 115 + int(math.sin(step_t * 4.5) * 16)
        _cutout_rect(draw, [cx + 75, ty - 110, cx + 365, ty + 110], 26, red)
        draw.text((cx + 170, ty - 54), "$?", font=load_font(96), fill=white)

    elif visual == "dynamic_bars":
        defaults = [("LISTED", "$20"), ("TRAP FEE", "+$9"), ("PAID", "$29")]
        bar_data = []
        for i in range(3):
            if i < len(items) and isinstance(items[i], (list, tuple)) and len(items[i]) >= 2:
                bar_data.append((str(items[i][0]).upper()[:10], str(items[i][1])[:8]))
            else:
                bar_data.append(defaults[i])
        heights, colors = [230, 380, 460], [(100, 116, 139), red, gold]
        base_y, bw, gap = 1300, 230, 62
        sx = cx - (3 * bw + 2 * gap) // 2
        for (lbl, val), th, col in zip(bar_data, heights, colors):
            bh = int(th * ease)
            bx0, by0 = sx, base_y - bh
            _cutout_rect(draw, [bx0, by0, bx0 + bw, base_y], 18, col)
            vb = draw.textbbox((0, 0), val, font=font_md)
            vx = bx0 + (bw - (vb[2] - vb[0])) // 2
            # Crisp outline pill behind value so it pops on ANY background
            _cutout_rect(draw, [vx - 18, by0 - 74, vx + (vb[2] - vb[0]) + 18, by0 - 16], 10, (30, 24, 20), border=4)
            draw.text((vx, by0 - 66), val, font=font_md, fill=white)
            lb = draw.textbbox((0, 0), lbl, font=font_sm)
            draw.text((bx0 + (bw - (lb[2] - lb[0])) // 2, base_y + 20), lbl, font=font_sm, fill=white)
            sx += bw + gap

    elif visual == "fee_receipt":
        _cutout_rect(draw, [cx - 310, 470, cx + 310, 1230], 24, (252, 250, 245), border=10)
        draw.text((cx - 175, 510), "RECEIPT", font=load_font(54), fill=dark)
        draw.line([cx - 255, 585, cx + 255, 585], fill=(148, 163, 184), width=4)
        rows = items[:3] if len(items) >= 3 else [["BASE", "$20"], ["HIDDEN FEE", "+$9"], ["TOTAL", "$29"]]
        ry = 645
        for idx, r in enumerate(rows):
            rl = str(r[0]).upper()[:12] if isinstance(r, (list, tuple)) and len(r) > 0 else "ITEM"
            rv = str(r[1])[:9] if isinstance(r, (list, tuple)) and len(r) > 1 else "$0"
            if idx == 1:
                draw.rounded_rectangle([cx - 270, ry - 20, cx + 270, ry + 66], radius=14, fill=(254, 226, 226), outline=red, width=4)
            col = red if idx == 1 else dark
            draw.text((cx - 240, ry), rl, font=font_md, fill=col)
            vb = draw.textbbox((0, 0), rv, font=font_md)
            draw.text((cx + 240 - (vb[2] - vb[0]), ry), rv, font=font_md, fill=col)
            ry += 170

    elif visual == "real_brain":
        _draw_puppet(draw, cx, cy + 120, t, energy, shirt_rgb=(21, 128, 61), scale=1.22, expression="greedy")
        p = int(math.sin(step_t * 6.0) * 10)
        bx, by = cx, 505
        lobes = [(-95, 0, 115, 95), (95, 0, 115, 95), (-60, -56, 78, 65), (60, -56, 78, 65), (0, 22, 88, 72)]
        for dx, dy, rx, ry in lobes:
            draw.ellipse([bx + dx - rx - 9 - p, by + dy - ry - 9 - p, bx + dx + rx + 9 + p, by + dy + ry + 9 + p], fill=white)
        for dx, dy, rx, ry in lobes:
            draw.ellipse([bx + dx - rx - p, by + dy - ry - p, bx + dx + rx + p, by + dy + ry + p], fill=(236, 72, 153))
        draw.line([bx, by - 102, bx, by + 92], fill=(157, 23, 77), width=6)
        for sx, sy in [(bx - 96, by - 15), (bx + 86, by - 25), (bx + 26, by + 38)]:
            draw.ellipse([sx - 13, sy - 13, sx + 13, sy + 13], fill=gold, outline=white, width=3)

    elif visual == "money_drain":
        _draw_puppet(draw, cx - 250, cy + 60, t, energy, shirt_rgb=(37, 99, 235), scale=1.25, expression="shock")
        _cutout_rect(draw, [cx + 90, cy - 125, cx + 410, cy + 310], 28, (51, 65, 85))
        draw.ellipse([cx + 165, cy - 10, cx + 335, cy + 160], fill=gold, outline=white, width=6)
        draw.text((cx + 225, cy + 30), "$", font=load_font(78), fill=dark)
        for c in range(5):
            prog = (t * 0.92 + c * 0.2) % 1.0
            px = int((cx - 115) + prog * 245)
            py = int((cy - 20) - math.sin(prog * math.pi) * 200)
            _cutout_rect(draw, [px - 46, py - 28, px + 46, py + 28], 8, (34, 197, 94), border=5)
            draw.text((px - 12, py - 18), "$", font=font_sm, fill=white)

    elif visual == "alarm_clock":
        shake = int(math.sin(t * 28.0) * 12)
        ax, ay, rad = cx + shake, cy - 25, 220
        draw.ellipse([ax - 190, ay - 255, ax - 70, ay - 145], fill=red, outline=white, width=8)
        draw.ellipse([ax + 70, ay - 255, ax + 190, ay - 145], fill=red, outline=white, width=8)
        draw.ellipse([ax - rad - 10, ay - rad - 10, ax + rad + 10, ay + rad + 10], fill=white)
        draw.ellipse([ax - rad, ay - rad, ax + rad, ay + rad], fill=(250, 247, 240), outline=dark, width=12)
        for k in range(12):
            a = k * (math.pi / 6.0)
            draw.line([ax + int(math.cos(a) * 168), ay + int(math.sin(a) * 168), ax + int(math.cos(a) * 196), ay + int(math.sin(a) * 196)], fill=dark, width=6)
        ang = t * 6.5 - math.pi / 2
        draw.line([ax, ay, ax + int(math.cos(ang) * 155), ay + int(math.sin(ang) * 155)], fill=red, width=12)
        draw.ellipse([ax - 18, ay - 18, ax + 18, ay + 18], fill=gold)

    elif visual == "phone_trap":
        _cutout_rect(draw, [cx - 220, 480, cx + 220, 1200], 46, (30, 41, 59), border=10)
        pop = int(math.sin(step_t * 6.0) * 10)
        _cutout_rect(draw, [cx - 170, 580 + pop, cx + 170, 710 + pop], 18, gold, border=6)
        draw.text((cx - 130, 622 + pop), "FREE TRIAL!", font=font_sm, fill=dark)
        _cutout_rect(draw, [cx - 165, 815, cx + 165, 925], 18, (34, 197, 94), border=6)
        draw.text((cx - 112, 850), "ACCEPT NOW", font=font_sm, fill=white)
        draw.text((cx - 88, 1105), "tiny hidden fee...", font=load_font(22), fill=(148, 163, 184))

    else:
        _draw_puppet(draw, cx - 165, cy + 60, t, energy, shirt_rgb=(15, 118, 110), scale=1.28, expression="explain")
        sx, sy = cx + 185, cy + 25
        sh = [(sx, sy - 185), (sx + 155, sy - 120), (sx + 128, sy + 70), (sx, sy + 185), (sx - 128, sy + 70), (sx - 155, sy - 120)]
        draw.polygon([(p[0] + 8, p[1] + 10) for p in sh], fill=(25, 22, 18))
        draw.polygon(sh, fill=(16, 185, 129), outline=white, width=10)
        draw.line([sx - 52, sy + 6, sx - 8, sy + 56], fill=white, width=16)
        draw.line([sx - 8, sy + 56, sx + 72, sy - 48], fill=white, width=16)


def draw_torn_paper_karaoke(draw: ImageDraw.ImageDraw, cap: dict[str, Any] | None, t: float, width: int, y_center: int) -> None:
    if not cap:
        return
    words = cap.get("words") or [{"word": w, "start": cap["start"], "end": cap["end"]} for w in cap["text"].split()]
    if not words:
        return

    age = max(0.0, t - float(cap["start"]))
    yc = y_center + int(max(0.0, 1.0 - age / 0.13) * 16)

    for fsz in (78, 68, 58, 48):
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
        if total_w <= width - 150:
            break

    pad_x, pad_y = 40, 26
    x0 = max(32, (width - (total_w + 2 * pad_x)) // 2)
    x1 = min(width - 32, x0 + total_w + 2 * pad_x)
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


def virtual_camera_crop(world_img: Image.Image, out_w: int, out_h: int, cam_mode: str, local_p: float) -> Image.Image:
    """Smooth eased camera pan & zoom across the oversized 1320x2200 paper-cutout world."""
    ww, wh = world_img.size
    eased = local_p * local_p * (3.0 - 2.0 * local_p)  # Smoothstep
    if cam_mode == "zoom_in":
        zoom = 1.0 + 0.18 * eased
        cx, cy = ww * 0.50, wh * 0.48
    elif cam_mode == "zoom_out":
        zoom = 1.18 - 0.16 * eased
        cx, cy = ww * 0.50, wh * 0.48
    elif cam_mode == "pan_right":
        zoom = 1.08
        cx, cy = ww * (0.44 + 0.12 * eased), wh * 0.48
    else:  # pan_left
        zoom = 1.08
        cx, cy = ww * (0.56 - 0.12 * eased), wh * 0.48

    cw = int(out_w / zoom)
    ch = int(out_h / zoom)
    left = max(0, min(ww - cw, int(cx - cw / 2)))
    top = max(0, min(wh - ch, int(cy - ch / 2)))
    return world_img.crop((left, top, left + cw, top + ch)).resize((out_w, out_h), Image.Resampling.BILINEAR)


def render_short_video(
    audio_path: Path,
    captions: list[dict[str, Any]],
    output_mp4: Path,
    badge_text: str,
    hook_headline: str,
    brand_tag: str,
    scenes: list[dict[str, Any]] | None = None,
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
            {"visual": "puppet_hook", "env": "store", "camera": "zoom_in", "items": []},
            {"visual": "fee_receipt", "env": "store", "camera": "pan_right", "items": []},
            {"visual": "real_brain", "env": "city_night", "camera": "zoom_in", "items": []},
            {"visual": "money_drain", "env": "apartment", "camera": "pan_left", "items": []},
            {"visual": "hero_shield", "env": "apartment", "camera": "zoom_out", "items": []},
        ]

    # Oversized 1320x2200 worlds for genuine cinema camera pan/zoom
    world_w, world_h = 1320, 2200
    worlds = {name: build_environment_backdrop(name, world_w, world_h) for name in ("apartment", "store", "city_night")}

    font_sm = load_font(34)
    font_md = load_font(46)

    repo_bgm = Path(__file__).resolve().parent.parent / "bgm.mp3"
    tmp_bgm = None
    if repo_bgm.exists():
        bgm_input = repo_bgm
    else:
        tmp_bgm = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_bgm.close()
        bgm_input = synthesize_warm_lofi_bgm(duration, Path(tmp_bgm.name))

    tmp_sfx = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_sfx.close()
    sfx_input = synthesize_sfx_track(duration, scenes, Path(tmp_sfx.name))

    # Sidechain audio ducking: BGM automatically dips cleanly whenever voice speaks!
    filter_complex = (
        f"[1:a]asplit=2[vo][vo_sc];"
        f"[2:a]volume={bgm_volume}[bg_raw];"
        f"[bg_raw][vo_sc]sidechaincompress=threshold=0.04:ratio=5:attack=25:release=250[bg_duck];"
        f"[3:a]volume=0.45[fx];"
        f"[vo][bg_duck][fx]amix=inputs=3:duration=first:dropout_transition=2[aout]"
    )

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
        "-i", str(audio_path),
        "-stream_loop", "-1", "-i", str(bgm_input),
        "-i", str(sfx_input),
        "-filter_complex", filter_complex,
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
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
            cur = scenes[s_idx]
            env_name = cur.get("env", "apartment")
            if env_name not in worlds:
                env_name = "apartment"

            # Draw character & props inside the full 1320x2200 lived-in paper world
            w_img = worlds[env_name].copy()
            draw_foreground_scene(
                ImageDraw.Draw(w_img),
                cur,
                world_w,
                world_h,
                t,
                local_p,
                energy,
                is_dark_env=(env_name == "city_night"),
                font_sm=font_sm,
                font_md=font_md,
            )

            # Virtual camera smooth pan & zoom to 1080x1920 cinema frame (ZERO robotic top template clutter!)
            frame = virtual_camera_crop(w_img, width, height, cur.get("camera", "zoom_in"), local_p)
            draw = ImageDraw.Draw(frame)

            # Clean torn-paper RED karaoke captions at bottom safe-zone (just like @og_sayak!)
            active_cap = None
            for cap in captions:
                if cap["start"] <= t <= cap["end"] + 0.16:
                    active_cap = cap
                    break
            draw_torn_paper_karaoke(draw, active_cap, t, width, y_center=1430)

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
