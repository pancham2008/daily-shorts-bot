"""Render a 1080x1920 vertical YouTube Short using Pillow + NumPy + FFmpeg."""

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
    """Decode audio to 16kHz mono WAV and compute per-frame RMS energy (0.0 to 1.0)."""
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
            sample_rate = wf.getframerate()
            n_frames = wf.getnframes()
            duration = n_frames / float(sample_rate)
            raw = wf.readframes(n_frames)

    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    total_video_frames = max(1, int(math.ceil(duration * fps)))
    samples_per_frame = max(1, int(sample_rate / fps))

    envelope = np.zeros(total_video_frames, dtype=np.float32)
    for i in range(total_video_frames):
        start = i * samples_per_frame
        end = min(len(samples), start + samples_per_frame)
        if start < len(samples):
            chunk = samples[start:end]
            envelope[i] = float(np.sqrt(np.mean(chunk * chunk))) if len(chunk) else 0.0

    peak = float(np.max(envelope)) if len(envelope) else 1.0
    if peak > 1e-6:
        envelope = np.clip(envelope / peak, 0.0, 1.0)
    return envelope, duration


def build_gradient_background(
    width: int, height: int, top_rgb: tuple[int, int, int], bottom_rgb: tuple[int, int, int]
) -> Image.Image:
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    top = np.array(top_rgb, dtype=np.float32)[None, None, :]
    bot = np.array(bottom_rgb, dtype=np.float32)[None, None, :]
    grad = (top * (1.0 - y) + bot * y).astype(np.uint8)
    grad = np.repeat(grad, width, axis=1)
    return Image.fromarray(grad, mode="RGB")


def find_active_caption(captions: list[dict[str, Any]], t: float) -> str:
    for cap in captions:
        if cap["start"] <= t <= cap["end"] + 0.12:
            return str(cap["text"])
    return ""


def render_short_video(
    audio_path: Path,
    captions: list[dict[str, Any]],
    output_mp4: Path,
    badge_text: str,
    hook_headline: str,
    brand_tag: str,
    accent_hex: str = "#E11D48",
    bg_top_hex: str = "#07070B",
    bg_bottom_hex: str = "#16070D",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    envelope, duration = extract_audio_envelope(audio_path, fps=fps)
    total_frames = len(envelope)

    accent_rgb = hex_to_rgb(accent_hex)
    base_bg = build_gradient_background(width, height, hex_to_rgb(bg_top_hex), hex_to_rgb(bg_bottom_hex))

    font_badge = load_font(34)
    font_headline = load_font(46)
    font_caption = load_font(86)
    font_brand = load_font(34)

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

    num_bars = 28
    bar_width = 16
    bar_gap = 12
    total_wave_w = num_bars * bar_width + (num_bars - 1) * bar_gap
    wave_start_x = (width - total_wave_w) // 2
    wave_center_y = int(height * 0.72)

    try:
        for frame_idx in range(total_frames):
            t = frame_idx / float(fps)
            energy = float(envelope[frame_idx])
            frame = base_bg.copy()
            draw = ImageDraw.Draw(frame)

            # Top badge pill
            badge_str = badge_text.upper()
            bbox = draw.textbbox((0, 0), badge_str, font=font_badge)
            bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
            px, py = 36, 16
            bx0 = (width - (bw + 2 * px)) // 2
            by0 = 180
            draw.rounded_rectangle(
                [bx0, by0, bx0 + bw + 2 * px, by0 + bh + 2 * py],
                radius=28,
                outline=accent_rgb,
                width=3,
                fill=(18, 18, 26),
            )
            draw.text((bx0 + px, by0 + py - 4), badge_str, font=font_badge, fill=accent_rgb)

            # Hook headline near top
            wrapped_head = textwrap.wrap(hook_headline.upper(), width=24)[:2]
            hy = by0 + bh + 2 * py + 44
            for line in wrapped_head:
                lb = draw.textbbox((0, 0), line, font=font_headline)
                lw = lb[2] - lb[0]
                draw.text(((width - lw) // 2, hy), line, font=font_headline, fill=(215, 220, 232))
                hy += 58

            # Center kinetic caption
            active_text = find_active_caption(captions, t)
            if active_text:
                lines = textwrap.wrap(active_text.upper(), width=14)[:3]
                line_h = 104
                block_h = len(lines) * line_h
                cy = (height - block_h) // 2 - 40
                for line in lines:
                    lb = draw.textbbox((0, 0), line, font=font_caption)
                    lw = lb[2] - lb[0]
                    lx = (width - lw) // 2
                    # Subtle accent drop shadow
                    draw.text((lx + 4, cy + 5), line, font=font_caption, fill=(0, 0, 0))
                    draw.text((lx, cy), line, font=font_caption, fill=(255, 255, 255))
                    cy += line_h

            # Audio-reactive waveform visualizer
            for b in range(num_bars):
                phase = math.sin(t * 9.0 + b * 0.55) * 0.5 + 0.5
                center_weight = 1.0 - abs((b - (num_bars - 1) / 2.0) / (num_bars / 2.0)) * 0.55
                bar_h = int(18 + (energy * 165 * (0.45 + 0.55 * phase) * center_weight))
                x0 = wave_start_x + b * (bar_width + bar_gap)
                y0 = wave_center_y - bar_h // 2
                y1 = wave_center_y + bar_h // 2
                draw.rounded_rectangle([x0, y0, x0 + bar_width, y1], radius=8, fill=accent_rgb)

            # Brand watermark & progress bar
            bb = draw.textbbox((0, 0), brand_tag, font=font_brand)
            draw.text(
                ((width - (bb[2] - bb[0])) // 2, int(height * 0.85)),
                brand_tag,
                font=font_brand,
                fill=(148, 163, 184),
            )
            progress = min(1.0, (frame_idx + 1) / float(total_frames))
            draw.rectangle([0, height - 14, int(width * progress), height], fill=accent_rgb)

            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()

    stderr_bytes = proc.stderr.read() if proc.stderr else b""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed (code {ret}): {stderr_bytes.decode('utf-8', errors='ignore')}")

    return output_mp4
