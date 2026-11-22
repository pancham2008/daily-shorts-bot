"""Render a 1080x1920 2D Stick-Figure / Minimalist Explainer YouTube Short using Pillow + NumPy + FFmpeg."""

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


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def extract_audio_envelope(audio_path: Path, fps: int) -> tuple[np.ndarray, float]:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp_wav:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(audio_path),
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "wav",
            tmp_wav.name,
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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


def build_base_canvas(width: int, height: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]) -> Image.Image:
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    top = np.array(top_rgb, dtype=np.float32)[None, None, :]
    bot = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    grad = (top * (1.0 - y) + bot * y).astype(np.uint8)
    grad = np.repeat(grad, width, axis=1)
    img = Image.fromarray(grad, mode="RGB")
    draw = ImageDraw.Draw(img)
    # Subtle minimalist dot grid
    for gx in range(48, width, 72):
        for gy in range(48, height, 72):
            draw.ellipse([gx - 2, gy - 2, gx + 2, gy + 2], fill=(30, 41, 59))
    return img


def find_active_caption(captions: list[dict[str, Any]], t: float) -> str:
    for cap in captions:
        if cap["start"] <= t <= cap["end"] + 0.14:
            return str(cap["text"])
    return ""


def _draw_stick_figure(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    t: float,
    energy: float,
    color: tuple[int, int, int],
    accent: tuple[int, int, int],
    scale: float = 1.0,
    pose: str = "explain",
) -> None:
    bob = int(math.sin(t * 4.5) * 6 * scale)
    r = int(48 * scale)
    hx, hy = cx, cy - int(115 * scale) + bob
    lw = max(4, int(9 * scale))

    # Head
    draw.ellipse([hx - r, hy - r, hx + r, hy + r], outline=color, width=lw, fill=(15, 23, 42))
    # Blinking eyes
    blink = (int(t * 10) % 37) == 0
    ey = hy - int(6 * scale)
    ex_off = int(16 * scale)
    if blink:
        draw.line([hx - ex_off - 7, ey, hx - ex_off + 7, ey], fill=accent, width=4)
        draw.line([hx + ex_off - 7, ey, hx + ex_off + 7, ey], fill=accent, width=4)
    else:
        draw.ellipse([hx - ex_off - 6, ey - 6, hx - ex_off + 6, ey + 6], fill=accent)
        draw.ellipse([hx + ex_off - 6, ey - 6, hx + ex_off + 6, ey + 6], fill=accent)

    # Talking mouth synced to audio energy
    mh = int(4 + energy * 14 * scale)
    mw = int(16 * scale)
    my = hy + int(18 * scale)
    draw.rounded_rectangle([hx - mw, my - mh // 2, hx + mw, my + mh // 2], radius=6, fill=color)

    # Body torso
    neck_y = hy + r
    hip_y = neck_y + int(130 * scale)
    draw.line([cx, neck_y, cx, hip_y], fill=color, width=lw)

    # Arms animated by pose
    sh_y = neck_y + int(28 * scale)
    wave_ang = math.sin(t * 5.0) * 18 * scale
    if pose == "explain":
        draw.line([cx, sh_y, cx - int(65 * scale), sh_y + int(52 * scale) + int(wave_ang * 0.4)], fill=color, width=lw)
        draw.line([cx, sh_y, cx + int(78 * scale), sh_y - int(32 * scale) + int(wave_ang)], fill=color, width=lw)
    elif pose == "shock":
        draw.line([cx, sh_y, cx - int(72 * scale), sh_y - int(45 * scale) + int(wave_ang * 0.5)], fill=color, width=lw)
        draw.line([cx, sh_y, cx + int(72 * scale), sh_y - int(45 * scale) - int(wave_ang * 0.5)], fill=color, width=lw)
    else:
        draw.line([cx, sh_y, cx - int(55 * scale), sh_y + int(55 * scale)], fill=color, width=lw)
        draw.line([cx, sh_y, cx + int(60 * scale), sh_y + int(20 * scale) + int(wave_ang * 0.5)], fill=color, width=lw)

    # Legs
    foot_y = hip_y + int(115 * scale)
    draw.line([cx, hip_y, cx - int(48 * scale), foot_y], fill=color, width=lw)
    draw.line([cx, hip_y, cx + int(48 * scale), foot_y], fill=color, width=lw)


def draw_2d_scene(
    draw: ImageDraw.ImageDraw,
    visual: str,
    stage: tuple[int, int, int, int],
    t: float,
    local_p: float,
    energy: float,
    accent: tuple[int, int, int],
    secondary: tuple[int, int, int],
    alert: tuple[int, int, int],
    font_sm: ImageFont.ImageFont,
    font_md: ImageFont.ImageFont,
) -> None:
    x0, y0, x1, y1 = stage
    cx = (x0 + x1) // 2
    cy = (y0 + y1) // 2 + 15
    white = (241, 245, 249)
    ease = min(1.0, local_p * 3.0)

    if visual == "stick_think":
        _draw_stick_figure(draw, cx - 120, cy + 45, t, energy, white, accent, scale=1.05, pose="explain")
        # Floating glowing lightbulb / question orb
        orb_y = cy - 95 + int(math.sin(t * 3.5) * 14)
        orb_x = cx + 145
        pulse = int(12 + math.sin(t * 6.0) * 8)
        draw.ellipse([orb_x - 75 - pulse, orb_y - 75 - pulse, orb_x + 75 + pulse, orb_y + 75 + pulse], outline=accent, width=3)
        draw.ellipse([orb_x - 68, orb_y - 68, orb_x + 68, orb_y + 68], fill=(30, 41, 59), outline=accent, width=5)
        draw.text((orb_x - 20, orb_y - 36), "?", font=load_font(64), fill=accent)
        # Thought trail dots
        for i, (dx, dy, rad) in enumerate([(25, -45, 10), (60, -70, 15)]):
            draw.ellipse([cx - 25 + dx - rad, cy - 20 + dy - rad, cx - 25 + dx + rad, cy - 20 + dy + rad], fill=secondary)

    elif visual == "price_bars":
        # 3-bar Decoy Pricing explainer
        bars = [
            ("SMALL", "$4", 150, (100, 116, 139)),
            ("MEDIUM", "$7", 275, alert),
            ("LARGE", "$7.50", 330, accent),
        ]
        base_y = y1 - 95
        bw = 155
        gap = 55
        start_x = cx - (3 * bw + 2 * gap) // 2
        for i, (lbl, price, target_h, col) in enumerate(bars):
            bh = int(target_h * ease)
            bx0 = start_x + i * (bw + gap)
            by0 = base_y - bh
            draw.rounded_rectangle([bx0, by0, bx0 + bw, base_y], radius=16, fill=col)
            pb = draw.textbbox((0, 0), price, font=font_md)
            draw.text((bx0 + (bw - (pb[2] - pb[0])) // 2, by0 - 52), price, font=font_md, fill=white)
            lb = draw.textbbox((0, 0), lbl, font=font_sm)
            draw.text((bx0 + (bw - (lb[2] - lb[0])) // 2, base_y + 16), lbl, font=font_sm, fill=(203, 213, 225))
        # Animated arrow pointing to trap bar (MEDIUM)
        arrow_y = base_y - int(275 * ease) - 105 + int(math.sin(t * 7.0) * 10)
        mx = start_x + bw + gap + bw // 2
        draw.polygon([(mx, arrow_y + 34), (mx - 22, arrow_y), (mx + 22, arrow_y)], fill=alert)
        tb = draw.textbbox((0, 0), "TRAP!", font=font_sm)
        draw.text((mx - (tb[2] - tb[0]) // 2, arrow_y - 42), "TRAP!", font=font_sm, fill=alert)

    elif visual == "money_drain":
        _draw_stick_figure(draw, cx - 210, cy + 50, t, energy, white, secondary, scale=0.95, pose="shock")
        # Corporate vault / magnet on right
        vx0, vy0, vx1, vy1 = cx + 115, cy - 115, cx + 315, cy + 125
        draw.rounded_rectangle([vx0, vy0, vx1, vy1], radius=24, fill=(30, 41, 59), outline=alert, width=5)
        draw.ellipse([vx0 + 55, vy0 + 65, vx1 - 55, vy1 - 65], outline=accent, width=6)
        draw.text((vx0 + 82, vy0 + 84), "$", font=load_font(58), fill=accent)
        # Flying coins along arc
        for c in range(5):
            prog = (t * 0.9 + c * 0.2) % 1.0
            px = int((cx - 120) + prog * 245)
            py = int((cy - 20) - math.sin(prog * math.pi) * 145)
            draw.ellipse([px - 22, py - 22, px + 22, py + 22], fill=accent, outline=white, width=3)
            draw.text((px - 9, py - 18), "$", font=font_sm, fill=(15, 23, 42))

    elif visual == "brain_hack":
        # Pulsing minimalist brain lobes + neural network nodes
        pulse = int(math.sin(t * 5.0) * 10)
        draw.ellipse([cx - 175 - pulse, cy - 125 - pulse, cx + 15, cy + 115 + pulse], fill=(24, 34, 52), outline=secondary, width=6)
        draw.ellipse([cx - 15, cy - 125 - pulse, cx + 175 + pulse, cy + 115 + pulse], fill=(24, 34, 52), outline=secondary, width=6)
        nodes = [
            (cx - 105, cy - 45),
            (cx - 55, cy + 35),
            (cx, cy - 25),
            (cx + 65, cy - 55),
            (cx + 95, cy + 30),
            (cx + 15, cy + 60),
        ]
        for i in range(len(nodes) - 1):
            draw.line([nodes[i], nodes[i + 1]], fill=accent, width=4)
        for i, (nx, ny) in enumerate(nodes):
            active = int(t * 6) % len(nodes) == i
            rad = 18 if active else 12
            draw.ellipse([nx - rad, ny - rad, nx + rad, ny + rad], fill=alert if active else accent)
        # Rotating reticle ring
        ang = t * 2.2
        rx = cx + int(math.cos(ang) * 205)
        ry = cy + int(math.sin(ang) * 155)
        draw.ellipse([rx - 14, ry - 14, rx + 14, ry + 14], fill=alert)

    elif visual == "fake_timer":
        # Urgency countdown clock + pulsing red ring
        rad = 145
        p_ring = int((t * 90) % 70)
        draw.ellipse([cx - rad - p_ring, cy - rad - p_ring, cx + rad + p_ring, cy + rad + p_ring], outline=alert, width=3)
        draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(24, 24, 36), outline=white, width=8)
        hand_ang = t * 5.5 - math.pi / 2
        hx = cx + int(math.cos(hand_ang) * (rad - 32))
        hy = cy + int(math.sin(hand_ang) * (rad - 32))
        draw.line([cx, cy, hx, hy], fill=alert, width=9)
        draw.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=accent)
        badge = "ONLY 2 LEFT!"
        bb = draw.textbbox((0, 0), badge, font=font_md)
        bw = bb[2] - bb[0]
        draw.rounded_rectangle([cx - bw // 2 - 28, y1 - 115, cx + bw // 2 + 28, y1 - 45], radius=18, fill=alert)
        draw.text((cx - bw // 2, y1 - 102), badge, font=font_md, fill=white)

    elif visual == "phone_trap":
        # Smartphone mockup with huge YES button vs shrinking hidden Cancel button
        px0, py0, px1, py1 = cx - 145, cy - 220, cx + 145, cy + 210
        draw.rounded_rectangle([px0, py0, px1, py1], radius=38, fill=(15, 23, 42), outline=secondary, width=6)
        draw.rounded_rectangle([cx - 45, py0 + 18, cx + 45, py0 + 30], radius=6, fill=(71, 85, 105))
        # Popping notification badge
        pop = int(math.sin(t * 7.0) * 8)
        draw.rounded_rectangle([px0 + 28, py0 + 68 + pop, px1 - 28, py0 + 150 + pop], radius=16, fill=(30, 41, 59), outline=accent, width=3)
        draw.text((px0 + 52, py0 + 92 + pop), "FREE TRIAL!", font=font_sm, fill=accent)
        # Giant glowing ACCEPT button
        draw.rounded_rectangle([px0 + 34, cy - 10, px1 - 34, cy + 72], radius=18, fill=accent)
        draw.text((cx - 88, cy + 12), "START NOW", font=font_sm, fill=(15, 23, 42))
        # Tiny faded cancel link
        draw.text((cx - 72, py1 - 68), "cancel hidden...", font=load_font(22), fill=(100, 116, 139))

    elif visual == "graph_spike":
        # Exponential rising cost/profit graph
        gx0, gy0, gx1, gy1 = x0 + 115, y0 + 125, x1 - 115, y1 - 115
        draw.line([gx0, gy1, gx1, gy1], fill=(148, 163, 184), width=5)
        draw.line([gx0, gy0, gx0, gy1], fill=(148, 163, 184), width=5)
        pts = []
        steps = 24
        max_i = max(2, int(steps * ease))
        for i in range(max_i + 1):
            frac = i / float(steps)
            px = int(gx0 + frac * (gx1 - gx0))
            py = int(gy1 - (frac ** 2.1) * (gy1 - gy0 - 20))
            pts.append((px, py))
        if len(pts) >= 2:
            draw.line(pts, fill=accent, width=10)
            lx, ly = pts[-1]
            draw.ellipse([lx - 18, ly - 18, lx + 18, ly + 18], fill=alert, outline=white, width=4)

    else:  # trap_shield
        # Glowing emerald/cyan shield + animated checkmark
        sh = [
            (cx, cy - 175),
            (cx + 150, cy - 115),
            (cx + 125, cy + 65),
            (cx, cy + 175),
            (cx - 125, cy + 65),
            (cx - 150, cy - 115),
        ]
        pulse = int(math.sin(t * 5.0) * 6)
        draw.polygon(sh, fill=(16, 42, 46), outline=secondary, width=8)
        # Checkmark
        draw.line([cx - 60, cy + 5 + pulse, cx - 12, cy + 55 + pulse], fill=accent, width=14)
        draw.line([cx - 12, cy + 55 + pulse, cx + 75, cy - 55 + pulse], fill=accent, width=14)


def render_short_video(
    audio_path: Path,
    captions: list[dict[str, Any]],
    output_mp4: Path,
    badge_text: str,
    hook_headline: str,
    brand_tag: str,
    scenes: list[dict[str, str]] | None = None,
    accent_hex: str = "#F59E0B",
    secondary_hex: str = "#38BDF8",
    alert_hex: str = "#EF4444",
    bg_top_hex: str = "#070B14",
    bg_bottom_hex: str = "#111827",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    envelope, duration = extract_audio_envelope(audio_path, fps=fps)
    total_frames = len(envelope)

    if not scenes:
        scenes = [
            {"visual": "stick_think", "label": "THE HIDDEN HOOK"},
            {"visual": "price_bars", "label": "THE PRICING TRAP"},
            {"visual": "brain_hack", "label": "BRAIN PSYCHOLOGY"},
            {"visual": "money_drain", "label": "WHERE MONEY GOES"},
            {"visual": "trap_shield", "label": "HOW TO BEAT IT"},
        ]

    accent = hex_to_rgb(accent_hex)
    secondary = hex_to_rgb(secondary_hex)
    alert = hex_to_rgb(alert_hex)
    base_bg = build_base_canvas(width, height, hex_to_rgb(bg_top_hex), hex_to_rgb(bg_bottom_hex))

    font_badge = load_font(32)
    font_headline = load_font(44)
    font_scene_lbl = load_font(30)
    font_caption = load_font(78)
    font_brand = load_font(30)
    font_sm = load_font(30)
    font_md = load_font(42)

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

    proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None

    stage = (70, 390, width - 70, 1080)
    num_bars = 24
    bar_w, bar_gap = 14, 12
    wave_w = num_bars * bar_w + (num_bars - 1) * bar_gap
    wave_x = (width - wave_w) // 2
    wave_y = 1665

    try:
        for idx in range(total_frames):
            t = idx / float(fps)
            energy = float(envelope[idx])
            progress = min(1.0, (idx + 1) / float(total_frames))

            scene_f = progress * len(scenes)
            s_idx = min(len(scenes) - 1, int(scene_f))
            local_p = scene_f - s_idx
            cur_scene = scenes[s_idx]

            frame = base_bg.copy()
            draw = ImageDraw.Draw(frame)

            # 1. Top badge pill
            b_str = badge_text.upper()
            bb = draw.textbbox((0, 0), b_str, font=font_badge)
            bw, bh = bb[2] - bb[0], bb[3] - bb[1]
            bx0 = (width - (bw + 64)) // 2
            draw.rounded_rectangle([bx0, 120, bx0 + bw + 64, 120 + bh + 28], radius=24, fill=(20, 27, 45), outline=accent, width=3)
            draw.text((bx0 + 32, 130), b_str, font=font_badge, fill=accent)

            # 2. Hook headline
            h_lines = textwrap.wrap(hook_headline.upper(), width=26)[:2]
            hy = 205
            for line in h_lines:
                lb = draw.textbbox((0, 0), line, font=font_headline)
                draw.text(((width - (lb[2] - lb[0])) // 2, hy), line, font=font_headline, fill=(241, 245, 249))
                hy += 54

            # 3. 2D Animation Stage card
            draw.rounded_rectangle(stage, radius=36, fill=(13, 19, 33), outline=(51, 65, 85), width=3)
            draw_2d_scene(
                draw=draw,
                visual=cur_scene.get("visual", "stick_think"),
                stage=stage,
                t=t,
                local_p=local_p,
                energy=energy,
                accent=accent,
                secondary=secondary,
                alert=alert,
                font_sm=font_sm,
                font_md=font_md,
            )
            # Scene label pill at top-left of stage
            slbl = cur_scene.get("label", "").upper()
            if slbl:
                sb = draw.textbbox((0, 0), slbl, font=font_scene_lbl)
                sw, sh = sb[2] - sb[0], sb[3] - sb[1]
                draw.rounded_rectangle([stage[0] + 28, stage[1] + 24, stage[0] + 64 + sw, stage[1] + 44 + sh], radius=14, fill=(30, 41, 59))
                draw.text((stage[0] + 46, stage[1] + 30), slbl, font=font_scene_lbl, fill=secondary)

            # 4. Synced bold kinetic captions below stage
            active_cap = find_active_caption(captions, t)
            if active_cap:
                c_lines = textwrap.wrap(active_cap.upper(), width=16)[:3]
                lh = 94
                cy = 1170 + (3 - len(c_lines)) * 35
                for line in c_lines:
                    cb = draw.textbbox((0, 0), line, font=font_caption)
                    cx_t = (width - (cb[2] - cb[0])) // 2
                    draw.text((cx_t + 4, cy + 5), line, font=font_caption, fill=(0, 0, 0))
                    draw.text((cx_t, cy), line, font=font_caption, fill=(255, 255, 255))
                    cy += lh

            # 5. Compact audio waveform + brand + progress bar
            for b in range(num_bars):
                phase = math.sin(t * 8.5 + b * 0.6) * 0.5 + 0.5
                bar_h = int(12 + energy * 85 * (0.4 + 0.6 * phase))
                wx = wave_x + b * (bar_w + bar_gap)
                draw.rounded_rectangle([wx, wave_y - bar_h // 2, wx + bar_w, wave_y + bar_h // 2], radius=6, fill=accent)

            br = draw.textbbox((0, 0), brand_tag, font=font_brand)
            draw.text(((width - (br[2] - br[0])) // 2, 1745), brand_tag, font=font_brand, fill=(148, 163, 184))
            draw.rectangle([0, height - 14, int(width * progress), height], fill=accent)

            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()

    stderr_bytes = proc.stderr.read() if proc.stderr else b""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed ({ret}): {stderr_bytes.decode('utf-8', errors='ignore')}")
    return output_mp4
