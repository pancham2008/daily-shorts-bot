"""Generate cinematic Netflix-documentary stills per scene via Cloudflare Workers AI Free Tier (@cf/black-forest-labs/flux-1-schnell) with smart 429 handling & Neuron-saving pacing."""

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

logger = get_logger("flux_art")

STYLE_SUFFIX = (
    "ultra-detailed cinematic film still, 35mm anamorphic lens, dramatic chiaroscuro volumetric lighting, "
    "hyper-realistic natural human expressions and textures, rich movie color grading, vertical 9:16 framing, "
    "strictly no text, no letters, no signs, no watermark, no collage"
)


class CloudflareDailyQuotaError(RuntimeError):
    """Raised when Cloudflare Workers AI daily 10,000-Neuron free quota is exhausted."""


def _call_cloudflare_flux(account_id: str, api_token: str, prompt: str, steps: int = 6) -> bytes:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    payload = json.dumps({"prompt": prompt[:1800], "steps": max(4, min(8, steps))}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "User-Agent": "daily-shorts-bot/14.3",
        },
        method="POST",
    )
    try:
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
    except urllib.error.HTTPError as err:
        err_body = ""
        try:
            err_body = err.read().decode("utf-8", errors="ignore")[:400]
        except Exception:
            pass
        low = err_body.lower()
        if err.code == 429 and ("10,000" in low or "daily free allocation" in low or "4006" in low or "3036" in low):
            raise CloudflareDailyQuotaError(
                f"Cloudflare daily 10,000 free Neurons quota exhausted (resets 00:00 UTC / 5:30 AM IST): {err_body}"
            ) from err
        raise RuntimeError(f"HTTP {err.code} {err.reason}: {err_body}") from err


def generate_scene_artworks(
    scenes: list[dict[str, Any]],
    art_dir: Path,
    steps: int = 6,
) -> list[dict[str, Any]]:
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()

    if art_dir.exists():
        for old in art_dir.glob("scene_*"):
            old.unlink(missing_ok=True)
    art_dir.mkdir(parents=True, exist_ok=True)

    if not account_id or not api_token:
        logger.warning("CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN missing — skipping FLUX generation.")
        return scenes

    # Cap at 6 steps by default (virtually identical quality to 8 steps on FLUX.1-schnell, saves ~25% daily Neurons)
    eff_steps = min(6, max(4, steps))
    enriched: list[dict[str, Any]] = []
    consecutive_429 = 0

    for idx, sc in enumerate(scenes):
        copy_sc = dict(sc)
        base_prompt = str(sc.get("image_prompt") or sc.get("narration") or "dramatic documentary scene").strip()
        full_prompt = f"{base_prompt}, {STYLE_SUFFIX}"

        fname = f"scene_{idx:02d}.jpg"
        dest = art_dir / fname

        if idx > 0:
            time.sleep(1.5)  # Polite pacing to avoid Cloudflare per-minute 429 burst limits

        img_bytes: bytes | None = None
        last_err: Exception | None = None
        for attempt_idx, wait_s in enumerate((6.0, 15.0, 0.0), start=1):
            try:
                use_steps = eff_steps if attempt_idx == 1 else 4
                img_bytes = _call_cloudflare_flux(account_id, api_token, full_prompt, steps=use_steps)
                if len(img_bytes) < 8_000:
                    raise ValueError("Generated image too small")
                consecutive_429 = 0
                break
            except CloudflareDailyQuotaError:
                # Fail fast immediately — do NOT waste 12 minutes rendering blank videos!
                raise
            except Exception as exc:
                last_err = exc
                if "429" in str(exc):
                    consecutive_429 += 1
                    if consecutive_429 >= 4 and idx <= 2:
                        raise CloudflareDailyQuotaError(
                            f"Cloudflare Workers AI returned repeated HTTP 429 on early scenes ({exc}). "
                            "Daily free quota or rate limit is active — stopping early to save GitHub Actions minutes."
                        ) from exc
                if wait_s > 0:
                    logger.warning(
                        "Scene %d/%d FLUX attempt %d failed (%s) — waiting %.0fs before retry...",
                        idx + 1,
                        len(scenes),
                        attempt_idx,
                        exc,
                        wait_s,
                    )
                    time.sleep(wait_s)

        if img_bytes:
            dest.write_bytes(img_bytes)
            copy_sc["imageSrc"] = f"art/{fname}"
            logger.info("Scene %d/%d FLUX cinema ready -> %s (%.1f KB)", idx + 1, len(scenes), fname, len(img_bytes) / 1024.0)
        else:
            logger.warning("Scene %d FLUX art failed: %s", idx + 1, last_err)
        enriched.append(copy_sc)

    return enriched
