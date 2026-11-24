"""100% Monetization-Safe (Apache 2.0 Commercial) Cinema Art Engine for @PanchamDocs:
Primary: Cloudflare FLUX.2 Klein 4B (@cf/black-forest-labs/flux-2-klein-4b — ~104 Neurons/img, Apache 2.0)
Fallback 1: Cloudflare FLUX.1 Schnell (@cf/black-forest-labs/flux-1-schnell — ~58-99 Neurons/img, Apache 2.0)
Fallback 2: Optional Cloudflare Account #2
Fallback 3: Wikimedia Commons Public Domain / CC Documentary Photos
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
import uuid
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


def _encode_multipart(fields: dict[str, str]) -> tuple[bytes, str]:
    boundary = f"----PanchamDocsBoundary{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for k, v in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode("utf-8"))
        chunks.append(f"{v}\r\n".encode("utf-8"))
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def _decode_cf_image_response(raw: bytes, ctype: str) -> bytes:
    if "image/" in ctype:
        return raw
    data = json.loads(raw.decode("utf-8"))
    b64_img = (data.get("result") or {}).get("image") or data.get("image")
    if not b64_img:
        raise RuntimeError(f"Cloudflare returned no image: {str(data)[:220]}")
    return base64.b64decode(b64_img)


def _call_flux2_klein_4b(account_id: str, api_token: str, prompt: str) -> bytes:
    """Primary: FLUX.2 Klein 4B (Apache 2.0 Commercial-Safe, ~104 Neurons/img, multipart/form-data)."""
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-2-klein-4b"
    body, content_type = _encode_multipart({"prompt": prompt[:1800], "width": "768", "height": "1024", "steps": "4"})
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Authorization": f"Bearer {api_token}", "Content-Type": content_type, "User-Agent": "daily-shorts-bot/16.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return _decode_cf_image_response(resp.read(), resp.headers.get("Content-Type", ""))
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="ignore")[:350]
        low = err_body.lower()
        if err.code == 429 and ("10,000" in low or "daily free allocation" in low or "4006" in low or "3036" in low):
            raise CloudflareQuotaExhausted(f"Daily 10,000 free Neurons exhausted: {err_body}") from err
        raise RuntimeError(f"FLUX2-4B HTTP {err.code}: {err_body}") from err


def _call_flux1_schnell(account_id: str, api_token: str, prompt: str, steps: int = 6) -> bytes:
    """Fallback: FLUX.1 Schnell (Apache 2.0 Commercial-Safe, ~58-99 Neurons/img, JSON)."""
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    payload = json.dumps({"prompt": prompt[:1800], "steps": max(4, min(8, steps))}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Authorization": f"Bearer {api_token}", "Content-Type": "application/json", "User-Agent": "daily-shorts-bot/16.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return _decode_cf_image_response(resp.read(), resp.headers.get("Content-Type", ""))
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="ignore")[:350]
        low = err_body.lower()
        if err.code == 429 and ("10,000" in low or "daily free allocation" in low or "4006" in low or "3036" in low):
            raise CloudflareQuotaExhausted(f"Daily 10,000 free Neurons exhausted: {err_body}") from err
        raise RuntimeError(f"FLUX1-Schnell HTTP {err.code}: {err_body}") from err


def _extract_search_query(scene: dict[str, Any], idx: int) -> str:
    raw = f"{scene.get('narration', '')} {scene.get('image_prompt', '')}"
    words = re.findall(r"[A-Za-z]{4,}", raw.lower())
    picked = [w for w in dict.fromkeys(words) if w not in STOPWORDS][:4]
    return " ".join(picked[:3]) if len(picked) >= 2 else FALLBACK_DOC_QUERIES[idx % len(FALLBACK_DOC_QUERIES)]


def _fetch_wikimedia_fallback_image(query: str, used_urls: set[str]) -> bytes | None:
    headers = {"User-Agent": "PanchamDocsBot/16.0 (https://github.com/panchamsupanekar/daily-shorts-bot)"}
    params = urllib.parse.urlencode(
        {"action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": "6", "gsrlimit": "8", "prop": "imageinfo", "iiprop": "url|mime|size", "iiurlwidth": "1200", "format": "json"}
    )
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://commons.wikimedia.org/w/api.php?{params}", headers=headers), timeout=20) as resp:
            pages = (json.loads(resp.read().decode("utf-8")).get("query") or {}).get("pages") or {}
    except Exception:
        return None
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        if str(info.get("mime", "")).lower() not in ("image/jpeg", "image/png"):
            continue
        img_url = info.get("thumburl") or info.get("url")
        if not img_url or img_url in used_urls:
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(img_url, headers=headers), timeout=25) as iresp:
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
    prefer_flux2 = True
    consecutive_429 = 0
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

        while active_acc_idx < len(accounts) and img_bytes is None:
            acc_label, acc_id, acc_tok = accounts[active_acc_idx]
            if idx > 0:
                time.sleep(1.5)

            switched = False
            try:
                if prefer_flux2:
                    try:
                        raw = _call_flux2_klein_4b(acc_id, acc_tok, full_prompt)
                        if len(raw) >= 8_000:
                            img_bytes = raw
                            source_label = f"{acc_label} FLUX.2-Klein-4B (Apache 2.0)"
                            consecutive_429 = 0
                    except CloudflareQuotaExhausted:
                        raise
                    except Exception as f2_exc:
                        logger.warning("[%s] FLUX.2-Klein-4B skipped (%s) — falling back to FLUX.1-Schnell.", acc_label, f2_exc)
                        if "400" in str(f2_exc) or "404" in str(f2_exc) or "7000" in str(f2_exc):
                            prefer_flux2 = False

                if img_bytes is None:
                    raw = _call_flux1_schnell(acc_id, acc_tok, full_prompt, steps=min(6, max(4, steps)))
                    if len(raw) >= 8_000:
                        img_bytes = raw
                        source_label = f"{acc_label} FLUX.1-Schnell (Apache 2.0)"
                        consecutive_429 = 0
            except CloudflareQuotaExhausted as qexc:
                logger.warning("[%s] %s — switching to next backup layer!", acc_label, qexc)
                active_acc_idx += 1
                consecutive_429 = 0
                switched = True
            except Exception as exc:
                if "429" in str(exc):
                    consecutive_429 += 1
                    time.sleep(6.0)
                    if consecutive_429 >= 3:
                        active_acc_idx += 1
                        consecutive_429 = 0
                        switched = True
                else:
                    logger.warning("[%s] Scene %d failed: %s", acc_label, idx + 1, exc)

            if not switched:
                break

        if img_bytes is None:
            q_primary = _extract_search_query(sc, idx)
            img_bytes = _fetch_wikimedia_fallback_image(q_primary, used_wiki_urls) or _fetch_wikimedia_fallback_image(
                FALLBACK_DOC_QUERIES[idx % len(FALLBACK_DOC_QUERIES)],
                used_wiki_urls,
            )
            if img_bytes is not None:
                source_label = f"Wikimedia Fallback ('{q_primary}')"

        if img_bytes:
            dest.write_bytes(img_bytes)
            copy_sc["imageSrc"] = f"art/{fname}"
            logger.info("Scene %d/%d ready via %s -> %s (%.1f KB)", idx + 1, len(scenes), source_label, fname, len(img_bytes) / 1024.0)
        enriched.append(copy_sc)

    return enriched
