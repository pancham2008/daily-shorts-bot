"""Upload a rendered Short to YouTube: uploads as UNLISTED first, waits 10-15 min for HD/checks, then auto-flips to PUBLIC."""

import os
import time
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def get_authenticated_service():
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()

    if not all([client_id, client_secret, refresh_token]):
        raise RuntimeError(
            "Missing YouTube OAuth secrets: YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN."
        )

    # IMPORTANT: Do NOT pass scopes= here so youtube.force-ssl refresh tokens work cleanly
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def upload_short(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    privacy_status: str = "public",
    category_id: str = "27",
    made_for_kids: bool = False,
    unlisted_wait_minutes: int = 12,
) -> dict[str, Any]:
    youtube = get_authenticated_service()

    target_privacy = str(privacy_status or "public").strip().lower()
    use_delayed_publish = target_privacy == "public" and unlisted_wait_minutes > 0
    initial_privacy = "unlisted" if use_delayed_publish else target_privacy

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
        },
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response.get("id", "")
    short_url = f"https://www.youtube.com/shorts/{video_id}" if video_id else ""
    final_privacy = initial_privacy

    if use_delayed_publish and video_id:
        print(f"      [YouTube] Uploaded as UNLISTED first: {short_url}")
        print(f"      [YouTube] Holding in UNLISTED for {unlisted_wait_minutes} minutes for HD processing & checks...")
        total_secs = int(unlisted_wait_minutes * 60)
        elapsed = 0
        step = 120  # log heartbeat every 2 minutes
        while elapsed < total_secs:
            nap = min(step, total_secs - elapsed)
            time.sleep(nap)
            elapsed += nap
            rem_min = max(0, (total_secs - elapsed) // 60)
            if elapsed < total_secs:
                print(f"      [YouTube] Still UNLISTED — {rem_min} min remaining before auto-publish...")

        # Re-authenticate cleanly in case token aged during wait, then flip to PUBLIC
        youtube_pub = get_authenticated_service()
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
        final_privacy = "public"
        print(f"      [YouTube] Auto-published to PUBLIC after {unlisted_wait_minutes} min: {short_url}")

    return {
        "video_id": video_id,
        "url": short_url,
        "privacy_status": final_privacy,
        "initial_privacy": initial_privacy,
        "unlisted_wait_minutes": unlisted_wait_minutes if use_delayed_publish else 0,
    }
