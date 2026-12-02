"""100% AI-Generated High-Tech 3D Animated Cinema Engine (Apache 2.0 Commercial-Safe, ZERO Random Stock Photos!):
Layer 1: Cloudflare Account #1 (@cf/black-forest-labs/flux-1-schnell, 6 steps)
Layer 2: Cloudflare Account #2 (auto-switch on 429 / daily quota)
NEVER dumps random unrelated Wikimedia stock photos!
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from src.utils import get_logger


EPISODE_COLOR_MOODS = [
    "dramatic amber and deep teal cinematic lighting, golden rim highlights",
    "cold midnight cobalt blue and silver moonlight chiaroscuro lighting",
    "warm sepia documentary glow with emerald shadow accents",
    "intense crimson-orange sunset contrast with slate-blue shadows",
    "crisp museum spotlighting with rich violet and gold atmospheric depth",
]

import random as _mood_rng
logger = get_logger("flux_art")

STYLE_SUFFIX = (
    "high-tech 3D stylized cinematic animation frame, Arcane and Netflix animated documentary art style, "
    "Unreal Engine 5 stylized render, crystal-clear visual storytelling, expressive 3D animated characters, "
    "dramatic volumetric neon and warm rim lighting, ultra-detailed crisp textures, vertical 9:16 framing, "
    "strictly no text, no letters, no signs, no watermark, no collage"
)


class CloudflareQuotaExhausted(RuntimeError):
    """Raised when a Cloudflare account hits its daily 10,000-Neuron free limit."""


def _get_cloudflare_accounts() -> list[tuple[str, str, str]]:
    accounts: list[tuple[str, str, str]] = []
    acc1 = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    tok1 = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if acc1 and tok1:
        accounts.append(("Cloudflare#1", acc1, tok1))
    acc2 = os.environ.get("CLOUDFLARE_ACCOUNT_ID_2", "").strip()
    tok2 = os.environ.get("CLOUDFLARE_API_TOKEN_2", "").strip()
    if acc2 and tok2:
        accounts.append(("Cloudflare#2", acc2, tok2))
    return accounts


def _call_flux1_schnell(account_id: str, api_token: str, prompt: str, steps: int = 6) -> bytes:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    payload = json.dumps({"prompt": prompt[:1800], "steps": max(4, min(8, steps))}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "User-Agent": "daily-shorts-bot/16.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
            if "image/" in resp.headers.get("Content-Type", ""):
                return raw
            data = json.loads(raw.decode("utf-8"))
            b64_img = (data.get("result") or {}).get("image") or data.get("image")
            if not b64_img:
                raise RuntimeError(f"Cloudflare FLUX returned no image: {str(data)[:220]}")
            return base64.b64decode(b64_img)
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="ignore")[:350]
        low = err_body.lower()
        if err.code == 429 and ("10,000" in low or "daily free allocation" in low or "4006" in low or "3036" in low):
            raise CloudflareQuotaExhausted(f"Daily 10,000 free Neurons exhausted: {err_body}") from err
        raise RuntimeError(f"HTTP {err.code}: {err_body}") from err


def generate_scene_artworks(
    scenes: list[dict[str, Any]],
    art_dir: Path,
    steps: int = 6,
) -> list[dict[str, Any]]:
    if art_dir.exists():
        for old in art_dir.glob("scene_*"):
            old.unlink(missing_ok=True)
    art_dir.mkdir(parents=True, exist_ok=True)

    accounts = _get_cloudflare_accounts()
    if not accounts:
        raise RuntimeError("Cloudflare credentials missing! Refusing to use random stock photos.")

    active_acc_idx = 0
    consecutive_429 = 0
    eff_steps = min(6, max(4, steps))
    enriched: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenes):
        copy_sc = dict(sc)
        base_prompt = str(sc.get("image_prompt") or sc.get("narration") or "high-tech 3D animated scene").strip()
        full_prompt = f"{base_prompt}, {STYLE_SUFFIX}"
        fname = f"scene_{idx:02d}.jpg"
        dest = art_dir / fname

        img_bytes: bytes | None = None
        source_label = ""

        while active_acc_idx < len(accounts) and img_bytes is None:
            acc_label, acc_id, acc_tok = accounts[active_acc_idx]
            if idx > 0:
                time.sleep(1.5)

            switched = False
            for attempt_idx, wait_s in enumerate((6.0, 14.0, 0.0), start=1):
                try:
                    use_steps = eff_steps if attempt_idx == 1 else 4
                    raw = _call_flux1_schnell(acc_id, acc_tok, full_prompt, steps=use_steps)
                    if len(raw) < 8_000:
                        raise ValueError("Generated image too small")
                    img_bytes = raw
                    source_label = f"{acc_label} 3D-Anim FLUX ({use_steps}-step)"
                    consecutive_429 = 0
                    break
                except CloudflareQuotaExhausted as qexc:
                    logger.warning("[%s] %s — switching to next Cloudflare account!", acc_label, qexc)
                    active_acc_idx += 1
                    consecutive_429 = 0
                    switched = True
                    break
                except Exception as exc:
                    if "429" in str(exc):
                        consecutive_429 += 1
                        if consecutive_429 >= 3:
                            logger.warning("[%s] Repeated 429 — switching to next Cloudflare account!", acc_label)
                            active_acc_idx += 1
                            consecutive_429 = 0
                            switched = True
                            break
                    if wait_s > 0:
                        logger.warning("[%s] Scene %d/%d retry in %.0fs (%s)", acc_label, idx + 1, len(scenes), wait_s, exc)
                        time.sleep(wait_s)
                    else:
                        logger.warning("[%s] Scene %d/%d failed: %s", acc_label, idx + 1, len(scenes), exc)
            if not switched:
                break

        if img_bytes:
            dest.write_bytes(img_bytes)
            copy_sc["imageSrc"] = f"art/{fname}"
            copy_sc["art_source"] = "ai_flux"
            logger.info("Scene %d/%d ready via %s -> %s (%.1f KB)", idx + 1, len(scenes), source_label, fname, len(img_bytes) / 1024.0)
        else:
            copy_sc["art_source"] = "missing"
            logger.error("Scene %d/%d AI generation failed (NO random stock fallback used).", idx + 1, len(scenes))
        enriched.append(copy_sc)

    return enriched
