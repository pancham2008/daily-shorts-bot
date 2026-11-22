"""Automatically read unanswered viewer comments/questions on recent Shorts and post engaging AI replies."""

import json
import os
import urllib.request
from pathlib import Path
from typing import Any


def _load_replied(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return set(json.loads(path.read_text(encoding="utf-8")).get("replied_ids", []))


def _save_replied(path: Path, ids: set[str]) -> None:
    path.write_text(json.dumps({"replied_ids": sorted(ids)[-500:]}, indent=2) + "\n", encoding="utf-8")


def _draft_reply_via_groq(video_title: str, commenter: str, comment_text: str) -> str:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key.startswith("gsk_"):
        return "Great point! Thanks for watching — subscribe for more hidden money traps every day!"

    prompt = (
        f"You are the friendly, sharp creator of a USA money-psychology YouTube Shorts channel.\n"
        f"Video title: {video_title}\n"
        f"Viewer ({commenter}) commented: {comment_text}\n\n"
        f"Write a short, warm, engaging reply (1-2 sentences, max 180 chars). "
        f"If they asked a question, answer it directly and clearly. Never sound robotic or spammy. Return ONLY the reply text."
    )
    payload = json.dumps(
        {
            "model": "openai/gpt-oss-20b",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
            "max_tokens": 120,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "daily-shorts-bot/8.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            txt = body["choices"][0]["message"]["content"].strip().strip('"')
            return txt[:240] if txt else "Thanks for sharing! Subscribe so you never fall for these traps again!"
    except Exception:
        return "Great catch! Thanks for watching — hit subscribe for more hidden traps every morning!"


def auto_reply_recent_comments(
    videos: list[dict[str, Any]], replied_path: Path, max_replies_per_run: int = 8
) -> list[str]:
    """Reply to up to max_replies_per_run new viewer comments on the 6 most recent Shorts. Returns list of viewer questions for strategy learning."""
    if not videos:
        return []
    cid = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    csec = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    rtok = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    if not all([cid, csec, rtok]):
        return []

    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials(
            token=None,
            refresh_token=rtok,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=cid,
            client_secret=csec,
        )
        creds.refresh(Request())
        yt = build("youtube", "v3", credentials=creds)
    except Exception as exc:
        print(f"      [Comments] Auth skipped: {exc}")
        return []

    replied_ids = _load_replied(replied_path)
    replies_sent = 0
    viewer_questions: list[str] = []

    for v in videos[-6:]:
        vid = v.get("video_id", "")
        if not vid or replies_sent >= max_replies_per_run:
            break
        try:
            resp = yt.commentThreads().list(part="snippet", videoId=vid, maxResults=10, order="time").execute()
        except Exception as exc:
            # Usually means OAuth token needs youtube.force-ssl scope — gracefully skip without failing upload!
            print(f"      [Comments] Skipped (add youtube.force-ssl scope to enable auto-replies): {exc}")
            return viewer_questions

        for item in resp.get("items", []):
            if replies_sent >= max_replies_per_run:
                break
            top_id = item["id"]
            if top_id in replied_ids:
                continue
            sn = item["snippet"]["topLevelComment"]["snippet"]
            text = str(sn.get("textDisplay", "")).strip()
            author = str(sn.get("authorDisplayName", "Viewer"))
            if not text:
                continue
            if "?" in text:
                viewer_questions.append(text[:140])

            reply_text = _draft_reply_via_groq(v.get("title", ""), author, text)
            try:
                yt.comments().insert(
                    part="snippet",
                    body={"snippet": {"parentId": top_id, "textOriginal": reply_text}},
                ).execute()
                replied_ids.add(top_id)
                replies_sent += 1
                print(f"      [Comments] Replied to {author}: {reply_text[:60]}...")
            except Exception as exc:
                print(f"      [Comments] Reply insert skipped: {exc}")
                break

    _save_replied(replied_path, replied_ids)
    return viewer_questions
