"""Generate rich, detailed, natural AI illustrations for every scene using Cloudflare Workers AI Free Tier (@cf/black-forest-labs/flux-1-schnell)."""

from __future__ import annotations

import base64
import json
import os
import urllib.request
from pathlib import Path
from typing import Any

from src.utils import get_logger, retry_with_backoff

logger = get_logger("flux_art")

STYLE_SUFFIX = (
    "cinematic storybook illustration, ultra-detailed natural textures, expressive realistic characters, "
    "warm golden rim lighting, rich painterly depth of field, vertical 9:16 portrait composition, "
    "strictly no text, no letters, no captions, no watermark"
)


def _call_cloudflare_flux(account_id: str, api_token: str, prompt: str, steps: int = 5) -> bytes:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    payload = json.dumps({"prompt": prompt[:1800], "steps": max(4, min(8, steps))}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "User-Agent": "daily-shorts-bot/10.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read()
        ctype = resp.headers.get("Content-Type", "")
        if "image/" in ctype:
            return raw
        data = json.loads(raw.decode("utf-8"))
        b64_img = (data.get("result") or {}).get("image") or data.get("image")
        if not b64_img:
            raise RuntimeError(f"Cloudflare FLUX returned no image: {str(data)[:220]}")
        return base64.b64decode(b64_img)


def generate_scene_artworks(
    scenes: list[dict[str, Any]],
    art_dir: Path,
    steps: int = 5,
) -> list[dict[str, Any]]:
    """Generate a bespoke high-detail FLUX.1-schnell JPEG illustration for every scene."""
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()

    if art_dir.exists():
        for old in art_dir.glob("scene_*.jpg"):
            old.unlink(missing_ok=True)
    art_dir.mkdir(parents=True, exist_ok=True)

    if not account_id or not api_token:
        logger.warning("CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN missing — cannot generate FLUX AI art.")
        return scenes

    enriched: list[dict[str, Any]] = []
    for idx, sc in enumerate(scenes):
        copy_sc = dict(sc)
        base_prompt = str(sc.get("image_prompt") or sc.get("narration") or "whimsical detailed cinematic scene").strip()
        full_prompt = f"{base_prompt}, {STYLE_SUFFIX}"

        fname = f"scene_{idx:02d}.jpg"
        dest = art_dir / fname
        try:
            img_bytes = retry_with_backoff(
                lambda: _call_cloudflare_flux(account_id, api_token, full_prompt, steps=steps),
                retries=2,
                base_delay=2.5,
                label=f"CloudflareFLUX(scene_{idx+1})",
            )
            if len(img_bytes) < 5_000:
                raise ValueError("Generated image too small")
            dest.write_bytes(img_bytes)
            copy_sc["imageSrc"] = f"art/{fname}"
            logger.info("Scene %d/%d FLUX art generated -> %s (%.1f KB)", idx + 1, len(scenes), fname, len(img_bytes) / 1024.0)
        except Exception as exc:
            logger.warning("Scene %d FLUX art failed: %s", idx + 1, exc)
        enriched.append(copy_sc)

    return enriched
