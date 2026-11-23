"""Optional zero-cost Telegram notifications: daily upload report & workflow failure alert."""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from src.utils import get_logger, redact_secrets

logger = get_logger("telegram")


def _post_telegram(text: str) -> bool:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        logger.info("Telegram skipped (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not configured).")
        return False

    payload = json.dumps(
        {"chat_id": chat_id, "text": redact_secrets(text)[:4000], "disable_web_page_preview": False}
    ).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status == 200:
                logger.info("Telegram message sent.")
                return True
    except Exception as exc:
        logger.warning("Telegram notification failed (non-blocking): %s", exc)
    return False


def send_telegram_report(
    title: str,
    topic: str,
    url: str,
    hook_style: str,
    is_part2: bool,
    best_hook: str,
    totals: dict[str, Any],
    privacy_status: str = "public",
) -> None:
    mode_line = "Mode: VIRAL PART-2 FOLLOW-UP" if is_part2 else "Mode: Fresh Daily Short"
    text = (
        f"Daily Short Ready (6 AM IST)\n\n"
        f"Title: {title}\n"
        f"Topic: {topic}\n"
        f"Hook A/B: {hook_style} (Top winner: {best_hook})\n"
        f"{mode_line}\n"
        f"Status: {privacy_status.upper()}\n"
        f"Link: {url}\n\n"
        f"Channel Tracked Totals ({totals.get('total_videos', 0)} Shorts):\n"
        f"Views: {totals.get('total_views', 0)} | Likes: {totals.get('total_likes', 0)} | Comments: {totals.get('total_comments', 0)}"
    )
    _post_telegram(text)


def send_failure_alert(stage: str, error_message: str) -> None:
    text = (
        f"ALERT: daily-shorts-bot run failed!\n"
        f"Stage: {stage}\n"
        f"Error: {redact_secrets(error_message)[:500]}"
    )
    _post_telegram(text)
