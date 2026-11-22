"""Send a free daily morning performance & upload report to Telegram (optional, zero cost)."""

import json
import os
import urllib.request
from typing import Any


def send_telegram_report(
    title: str,
    topic: str,
    url: str,
    hook_style: str,
    is_part2: bool,
    best_hook: str,
    totals: dict[str, int],
) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("      [Telegram] Skipped (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not configured).")
        return

    mode_line = "🔥 Mode: VIRAL PART-2 FOLLOW-UP" if is_part2 else "⚡ Mode: Fresh Daily Short"
    text = (
        f"✅ Daily Short Uploaded (6 AM IST)\n\n"
        f"🎬 {title}\n"
        f"🧠 Topic: {topic}\n"
        f"🪝 Hook A/B: {hook_style} (Top winner: {best_hook})\n"
        f"{mode_line}\n"
        f"🔗 {url}\n\n"
        f"📊 Channel Tracked Totals ({totals.get('total_videos', 0)} Shorts):\n"
        f"👁 Views: {totals.get('total_views', 0)} | 👍 Likes: {totals.get('total_likes', 0)} | 💬 Comments: {totals.get('total_comments', 0)}"
    )

    payload = json.dumps({"chat_id": chat_id, "text": text, "disable_web_page_preview": False}).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status == 200:
                print("      [Telegram] Daily morning report sent!")
    except Exception as exc:
        print(f"      [Telegram] Notification failed (non-blocking): {exc}")
