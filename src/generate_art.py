"""3-Layer Zero-Downtime Cinema Art Engine (₹0 Forever):
Layer 1: Cloudflare Workers AI Account #1 (@cf/black-forest-labs/flux-1-schnell, 6 steps)
Layer 2: Optional Cloudflare Workers AI Account #2 (auto-switch on 429 / daily quota)
Layer 3: Always-On Wikimedia Commons HD Documentary Photo Fallback (no API key, never fails)
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.parse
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

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "under", "near", "through",
    "ultra", "detailed", "cinematic", "film", "still", "35mm", "anamorphic", "lens", "dramatic",
    "chiaroscuro", "volumetric", "lighting", "hyper", "realistic", "natural", "human", "expressions",
    "textures", "rich", "movie", "color", "grading", "vertical", "framing", "strictly", "text",
    "letters", "signs", "watermark", "collage", "shot", "angle", "close", "wide", "medium", "camera",
    "scene", "frame", "photo", "image", "dark", "moody", "shadows", "glow", "depth", "field",
}

FALLBACK_DOC_QUERIES = [
    "historic architecture night",
    "vintage museum gallery",
    "dramatic storm ocean ship",
    "old bank vault corridor",
    "classic detective noir street",
    "industrial bridge engineering",
    "mountain summit snow dramatic",
    "historic archive newspaper",
]


class CloudflareQuotaExhausted(RuntimeError):
    """Raised when a Cloudflare account hits its daily 10,000-Neuron free limit."""


def _get_cloudflare_accounts() -> list[tuple[str, str, str]]:
    """Return all configured (label, account_id, api_token) Cloudflare accounts in priority order."""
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


def _call_cloudflare_flux(account_id: str, api_token: str, prompt: str, steps: int = 6) -> bytes:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    payload = json.dumps({"prompt": prompt[:1800], "steps": max(4, min(8, steps))}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "User-Agent": "daily-shorts-bot/14.4",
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
            err_body = err.read().decode("utf-8", errors="ignore")[:350]
        except Exception:
            pass
        low = err_body.lower()
        if err.code == 429 and ("10,000" in low or "daily free allocation" in low or "4006" in low or "3036" in low):
            raise CloudflareQuotaExhausted(f"Daily 10,000 free Neurons exhausted: {err_body}") from err
        raise RuntimeError(f"HTTP {err.code} {err.reason}: {err_body}") from err


def _extract_search_query(scene: dict[str, Any], idx: int) -> str:
    raw = f"{scene.get('narration', '')} {scene.get('image_prompt', '')}"
    words = re.findall(r"[A-Za-z]{4,}", raw.lower())
    picked: list[str] = []
    for w in words:
        if w not in STOPWORDS and w not in picked:
            picked.append(w)
        if len(picked) >= 4:
            break
    if len(picked) >= 2:
        return " ".join(picked[:3])
    return FALLBACK_DOC_QUERIES[idx % len(FALLBACK_DOC_QUERIES)]


def _fetch_wikimedia_fallback_image(query: str, used_urls: set[str]) -> bytes | None:
    """Layer 3 Emergency Fallback: Free, zero-key real documentary photo from Wikimedia Commons."""
    headers = {"User-Agent": "PanchamDocsBot/1.0 (https://github.com/panchamsupanekar/daily-shorts-bot)"}
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"{query} filetype:bitmap",
            "gsrnamespace": "6",
            "gsrlimit": "8",
            "prop": "imageinfo",
            "iiprop": "url|mime|size",
            "iiurlwidth": "1200",
            "format": "json",
        }
    )
    api_url = f"https://commons.wikimedia.org/w/api.php?{params}"
    try:
        req = urllib.request.Request(api_url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        logger.warning("Wikimedia search failed for '%s': %s", query, exc)
        return None

    pages = (data.get("query") or {}).get("pages") or {}
    for page in pages.values():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = str(info.get("mime", "")).lower()
        if mime not in ("image/jpeg", "image/png"):
            continue
        img_url = info.get("thumburl") or info.get("url")
        if not img_url or img_url in used_urls:
            continue
        try:
            img_req = urllib.request.Request(img_url, headers=headers)
            with urllib.request.urlopen(img_req, timeout=25) as iresp:
                raw = iresp.read()
                if len(raw) >= 12_000:
                    used_urls.add(img_url)
                    return raw
        except Exception:
            continue
    return None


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
    active_acc_idx = 0
    consecutive_429 = 0
    eff_steps = min(6, max(4, steps))
    used_wiki_urls: set[str] = set()
    enriched: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenes):
        copy_sc = dict(sc)
        base_prompt = str(sc.get("image_prompt") or sc.get("narration") or "dramatic documentary scene").strip()
        full_prompt = f"{base_prompt}, {STYLE_SUFFIX}"
        fname = f"scene_{idx:02d}.jpg"
        dest = art_dir / fname

        img_bytes: bytes | None = None
        source_label = ""

        # --- LAYER 1 & LAYER 2: Cloudflare Workers AI Accounts (Auto-Switch on 429 / Daily Quota) ---
        while active_acc_idx < len(accounts) and img_bytes is None:
            acc_label, acc_id, acc_tok = accounts[active_acc_idx]
            if idx > 0:
                time.sleep(1.5)  # Polite pacing prevents per-minute 429 bursts

            switched = False
            for attempt_idx, wait_s in enumerate((6.0, 14.0, 0.0), start=1):
                try:
                    use_steps = eff_steps if attempt_idx == 1 else 4
                    raw = _call_cloudflare_flux(acc_id, acc_tok, full_prompt, steps=use_steps)
                    if len(raw) < 8_000:
                        raise ValueError("Generated image too small")
                    img_bytes = raw
                    source_label = f"{acc_label} FLUX ({use_steps}-step)"
                    consecutive_429 = 0
                    break
                except CloudflareQuotaExhausted as qexc:
                    logger.warning("[%s] %s — switching to next backup layer!", acc_label, qexc)
                    active_acc_idx += 1
                    consecutive_429 = 0
                    switched = True
                    break
                except Exception as exc:
                    if "429" in str(exc):
                        consecutive_429 += 1
                        if consecutive_429 >= 3:
                            logger.warning(
                                "[%s] Repeated HTTP 429 (%s) — switching to next backup layer!",
                                acc_label,
                                exc,
                            )
                            active_acc_idx += 1
                            consecutive_429 = 0
                            switched = True
                            break
                    if wait_s > 0:
                        logger.warning(
                            "[%s] Scene %d/%d attempt %d failed (%s) — retrying in %.0fs...",
                            acc_label,
                            idx + 1,
                            len(scenes),
                            attempt_idx,
                            exc,
                            wait_s,
                        )
                        time.sleep(wait_s)
                    else:
                        logger.warning("[%s] Scene %d/%d failed: %s", acc_label, idx + 1, len(scenes), exc)
            if not switched:
                break

        # --- LAYER 3: Always-On ₹0 Wikimedia Commons Documentary Photo Fallback ---
        if img_bytes is None:
            q_primary = _extract_search_query(sc, idx)
            img_bytes = _fetch_wikimedia_fallback_image(q_primary, used_wiki_urls)
            if img_bytes is None:
                img_bytes = _fetch_wikimedia_fallback_image(
                    FALLBACK_DOC_QUERIES[idx % len(FALLBACK_DOC_QUERIES)],
                    used_wiki_urls,
                )
            if img_bytes is not None:
                source_label = f"Wikimedia Fallback ('{q_primary}')"

        if img_bytes:
            dest.write_bytes(img_bytes)
            copy_sc["imageSrc"] = f"art/{fname}"
            logger.info(
                "Scene %d/%d ready via %s -> %s (%.1f KB)",
                idx + 1,
                len(scenes),
                source_label,
                fname,
                len(img_bytes) / 1024.0,
            )
        else:
            logger.warning("Scene %d/%d could not obtain image from any layer.", idx + 1, len(scenes))

        enriched.append(copy_sc)

    return enriched
