"""Hardened YouTube Data API v3 Uploader: validate MP4 -> upload UNLISTED -> instant Telegram preview alert -> wait 12m -> verify processing -> publish PUBLIC."""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.notify_telegram import _post_telegram
from src.render_video import validate_rendered_video
from src.utils import get_logger, retry_with_backoff

logger = get_logger("youtube_upload")


def get_authenticated_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()

    if not all([client_id, client_secret, refresh_token]):
        raise RuntimeError(
            "Missing YouTube OAuth secrets: YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN."
        )

    # Leave scopes unset so youtube.force-ssl refresh tokens work for upload, status update, analytics & comments.
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def compute_next_ist_publish_at(target_ist_hour: int = 6, target_ist_minute: int = 0) -> str | None:
    """If current time is between 2:00 AM and 5:45 AM IST, return today's target IST time in UTC ISO-8601 for native YouTube scheduling."""
    from datetime import timedelta

    now_utc = datetime.now(timezone.utc)
    ist_offset = timedelta(hours=5, minutes=30)
    now_ist = now_utc + ist_offset
    target_ist = now_ist.replace(hour=target_ist_hour, minute=target_ist_minute, second=0, microsecond=0)
    diff_mins = (target_ist - now_ist).total_seconds() / 60.0
    if 15.0 <= diff_mins <= 240.0:
        target_utc = target_ist - ist_offset
        return target_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    return None


def check_duplicate_upload(history: list[dict[str, Any]], topic: str, title: str) -> bool:
    """Return True if an identical topic or title was already uploaded today (UTC)."""
    today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    t_low = topic.strip().lower()
    ti_low = title.strip().lower()
    for item in history:
        if str(item.get("uploaded_at", "")).startswith(today_prefix):
            if str(item.get("topic", "")).strip().lower() == t_low or str(item.get("title", "")).strip().lower() == ti_low:
                return True
    return False


def verify_video_processing(youtube: Any, video_id: str) -> tuple[bool, str]:
    """Inspect YouTube uploadStatus & processingDetails before flipping from Unlisted to Public."""
    try:
        resp = youtube.videos().list(part="status,processingDetails", id=video_id).execute()
        items = resp.get("items", [])
        if not items:
            return False, "video_not_found"
        st = items[0].get("status", {})
        proc = items[0].get("processingDetails", {})
        upload_status = str(st.get("uploadStatus", "unknown")).lower()
        proc_status = str(proc.get("processingStatus", "unknown")).lower()

        if upload_status in ("failed", "rejected", "deleted"):
            return False, f"upload_status={upload_status}"
        if proc_status in ("failed", "terminated"):
            return False, f"processing_status={proc_status}"
        return True, f"upload={upload_status}, processing={proc_status}"
    except Exception as exc:
        logger.warning("Processing status check returned warning (%s); proceeding cautiously.", exc)
        return True, "check_unavailable"


def upload_short(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    privacy_status: str = "public",
    category_id: str = "27",
    made_for_kids: bool = False,
    unlisted_wait_minutes: int = 12,
    schedule_ist_hour: int | None = 6,
    history: list[dict[str, Any]] | None = None,
    topic: str = "",
) -> dict[str, Any]:
    from googleapiclient.http import MediaFileUpload

    # 1. Pre-upload video integrity verification
    validate_rendered_video(video_path)

    # 2. Duplicate upload protection
    if history and check_duplicate_upload(history, topic, title):
        raise RuntimeError(f"Duplicate upload prevented: '{title}' was already uploaded today.")

    youtube = get_authenticated_service()
    target_privacy = str(privacy_status or "public").strip().lower()
    publish_at_iso = compute_next_ist_publish_at(schedule_ist_hour, 0) if (target_privacy == "public" and schedule_ist_hour is not None) else None
    use_delayed_publish = target_privacy == "public" and not publish_at_iso and unlisted_wait_minutes > 0
    initial_privacy = "private" if publish_at_iso else ("unlisted" if use_delayed_publish else target_privacy)

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags[:15],
            "categoryId": str(category_id),
        },
        "status": {
            "privacyStatus": initial_privacy,
            "selfDeclaredMadeForKids": bool(made_for_kids),
            **({"publishAt": publish_at_iso} if publish_at_iso else {}),
        },
    }

    def _do_upload() -> dict[str, Any]:
        media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
        request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
        resp = None
        while resp is None:
            _, resp = request.next_chunk()
        return resp

    response = retry_with_backoff(_do_upload, retries=2, base_delay=5.0, label="YouTube videos.insert")
    video_id = response.get("id", "")
    if not video_id:
        raise RuntimeError("YouTube upload returned no video ID.")
    short_url = f"https://www.youtube.com/shorts/{video_id}"
    final_privacy = initial_privacy
    processing_note = f"scheduled_public_at_{publish_at_iso}" if publish_at_iso else "direct_upload"
    if publish_at_iso:
        logger.info("Uploaded early & SCHEDULED for %d:00 AM IST (%s): %s", schedule_ist_hour or 6, publish_at_iso, short_url)

    if use_delayed_publish:
        logger.info("Uploaded as UNLISTED first: %s", short_url)
        # Send instant Telegram notification as soon as the Short enters UNLISTED
        _post_telegram(
            f"UNLISTED Preview Ready!\n\n"
            f"Title: {title}\n"
            f"Status: UNLISTED (Auto-publishing to PUBLIC in {unlisted_wait_minutes} min after HD check)\n"
            f"Preview Link: {short_url}"
        )
        logger.info("Holding in UNLISTED for %d minutes for HD processing & platform checks...", unlisted_wait_minutes)
        total_secs = int(unlisted_wait_minutes * 60)
        elapsed = 0
        step = 120
        while elapsed < total_secs:
            nap = min(step, total_secs - elapsed)
            time.sleep(nap)
            elapsed += nap
            rem_min = max(0, (total_secs - elapsed) // 60)
            if elapsed < total_secs:
                logger.info("Still UNLISTED — %d min remaining before processing check & publish...", rem_min)

        youtube_pub = get_authenticated_service()
        is_ready, processing_note = verify_video_processing(youtube_pub, video_id)
        extra_polls = 0
        while is_ready and "processing=processing" in processing_note and extra_polls < 3:
            logger.info("YouTube still processing HD (%s); waiting 60s more before Public...", processing_note)
            time.sleep(60)
            extra_polls += 1
            is_ready, processing_note = verify_video_processing(youtube_pub, video_id)
        if not is_ready:
            logger.error("Video failed YouTube processing check (%s) — keeping UNLISTED for safety!", processing_note)
            return {
                "video_id": video_id,
                "url": short_url,
                "privacy_status": "unlisted",
                "initial_privacy": "unlisted",
                "unlisted_wait_minutes": unlisted_wait_minutes,
                "processing_status": processing_note,
            }

        def _flip_public() -> None:
            youtube_pub.videos().update(
                part="status",
                body={
                    "id": video_id,
                    "status": {
                        "privacyStatus": "public",
                        "selfDeclaredMadeForKids": bool(made_for_kids),
                    },
                },
            ).execute()

        retry_with_backoff(_flip_public, retries=2, base_delay=3.0, label="YouTube videos.update(public)")
        final_privacy = "public"
        logger.info("Published to PUBLIC after %d min (%s): %s", unlisted_wait_minutes, processing_note, short_url)

    return {
        "video_id": video_id,
        "url": short_url,
        "privacy_status": final_privacy,
        "initial_privacy": initial_privacy,
        "unlisted_wait_minutes": unlisted_wait_minutes if use_delayed_publish else 0,
        "processing_status": processing_note,
    }
