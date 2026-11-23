"""Fetch real, topic-matched HD moving video clips per scene via free Pexels API (+ optional Pixabay fallback)."""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from src.utils import get_logger, retry_with_backoff

logger = get_logger("footage")


def _pick_best_pexels_file(video_files: list[dict[str, Any]]) -> str:
    """Select an HD (720p-1080p) MP4 stream from Pexels video_files without downloading bloated 4K files."""
    mp4s = [f for f in video_files if f.get("file_type") == "video/mp4" and f.get("link")]
    if not mp4s:
        return ""
    # Prefer portrait HD around 720-1080 width
    portrait = [f for f in mp4s if int(f.get("height") or 0) >= int(f.get("width") or 0)]
    pool = portrait or mp4s
    pool.sort(key=lambda f: abs(int(f.get("width") or 720) - 720))
    return str(pool[0]["link"])


def _search_pexels(query: str, api_key: str, used_ids: set[str]) -> tuple[str, str] | None:
    q = urllib.parse.quote(query.strip())
    for orient in ("portrait", ""):
        url = f"https://api.pexels.com/v1/videos/search?query={q}&per_page=10"
        if orient:
            url += f"&orientation={orient}"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": api_key,
                "User-Agent": "daily-shorts-bot/3.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for vid in data.get("videos", []):
                vid_id = f"pexels_{vid.get('id')}"
                if vid_id in used_ids:
                    continue
                link = _pick_best_pexels_file(vid.get("video_files", []))
                if link:
                    return vid_id, link
        except Exception as exc:
            logger.warning("Pexels search failed for '%s': %s", query, exc)
    return None


def _search_pixabay(query: str, api_key: str, used_ids: set[str]) -> tuple[str, str] | None:
    q = urllib.parse.quote(query.strip())
    url = f"https://pixabay.com/api/videos/?key={api_key}&q={q}&per_page=10&safesearch=true"
    req = urllib.request.Request(url, headers={"User-Agent": "daily-shorts-bot/3.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for hit in data.get("hits", []):
            vid_id = f"pixabay_{hit.get('id')}"
            if vid_id in used_ids:
                continue
            vids = hit.get("videos", {})
            for tier in ("medium", "large", "small"):
                link = str(vids.get(tier, {}).get("url", "")).strip()
                if link:
                    return vid_id, link
    except Exception as exc:
        logger.warning("Pixabay search failed for '%s': %s", query, exc)
    return None


def _download_clip(url: str, dest: Path) -> None:
    def _do() -> None:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; daily-shorts-bot/3.0)"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            dest.write_bytes(resp.read())
        if dest.stat().st_size < 20_000:
            raise ValueError("Downloaded clip too small")

    retry_with_backoff(_do, retries=2, base_delay=2.0, label=f"Download({dest.name})")


def fetch_scene_clips(
    scenes: list[dict[str, Any]],
    clips_dir: Path,
) -> list[dict[str, Any]]:
    """Download unique real HD stock video clips matching each scene's exact video_query."""
    pexels_key = os.environ.get("PEXELS_API_KEY", "").strip()
    pixabay_key = os.environ.get("PIXABAY_API_KEY", "").strip()

    if clips_dir.exists():
        for old in clips_dir.glob("scene_*.mp4"):
            old.unlink(missing_ok=True)
    clips_dir.mkdir(parents=True, exist_ok=True)

    if not pexels_key and not pixabay_key:
        logger.warning("No PEXELS_API_KEY or PIXABAY_API_KEY set — scenes will use fallback dark gradient.")
        return scenes

    used_ids: set[str] = set()
    enriched: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenes):
        copy_sc = dict(sc)
        queries = [
            str(sc.get("video_query", "")).strip(),
            str(sc.get("fallback_query", "")).strip(),
            "person shopping city street",
        ]
        queries = [q for q in queries if q]

        found: tuple[str, str] | None = None
        for q in queries:
            if pexels_key and not found:
                found = _search_pexels(q, pexels_key, used_ids)
            if pixabay_key and not found:
                found = _search_pixabay(q, pixabay_key, used_ids)
            if found:
                break

        if found:
            vid_id, link = found
            used_ids.add(vid_id)
            fname = f"scene_{idx:02d}.mp4"
            dest = clips_dir / fname
            try:
                _download_clip(link, dest)
                copy_sc["videoSrc"] = f"clips/{fname}"
                copy_sc["footage_id"] = vid_id
                logger.info("Scene %d/%d matched '%s' -> %s (%s)", idx + 1, len(scenes), queries[0], fname, vid_id)
            except Exception as exc:
                logger.warning("Scene %d clip download failed (%s)", idx + 1, exc)
        else:
            logger.warning("Scene %d/%d found no stock clip for queries=%s", idx + 1, len(scenes), queries)

        enriched.append(copy_sc)

    return enriched
