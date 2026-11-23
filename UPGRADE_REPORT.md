# PanchamDocs `daily-shorts-bot` v2 — Audit & Upgrade Report

## Audit Summary
Reconstructed and audited all 27 files across the existing V1–V10 pipeline. Key gaps identified and resolved:
1. **State Safety:** Replaced plain file writes with atomic temp-file swaps + `.bak` recovery (`src/utils.py`).
2. **Analytics Fidelity:** Fixed public fallback returning `0` on network errors; unavailable metrics are now explicitly marked `"unavailable"` and never corrupt averages.
3. **Upload Safety:** Added `ffprobe` MP4 validation, same-day duplicate guard, 12-minute Unlisted hold, and `processingStatus` verification before flipping to Public.
4. **Comment Moderation:** Added regex spam filter (links, crypto/WhatsApp scams) and high-risk safety filter (threats, self-harm, legal/credential phishing).
5. **RSS & Factual Grounding:** Upgraded from 2 generic feeds to 5 category-mapped USA feeds with publisher credibility scoring and source citation pass-through.
6. **3D Visuals & Audio:** Upgraded camera motion per scene, studio rim lighting, real 3D phone UI & contract stamp, proportional bars, dollar caption emphasis, 0.35s twist BGM silence drop, and per-scene SFX.
7. **DevOps & Cost:** Removed unused `pillow`, added `pip`/`npm` caching, `concurrency` lock, and `45m` timeout to stay comfortably within GitHub Actions' 2,000 free Linux minutes/month (~550–650 min/month estimated at 18–21 min/day including the 12-min Unlisted hold).

## Features Requiring Live API Credentials (Not Executed Offline)
- Groq Free Tier script & critique generation (`GEMINI_API_KEY`)
- Live `edge-tts` synthesis & YouTube Data API v3 upload/analytics/comments (`YOUTUBE_*` secrets)
- Optional Telegram notifications (`TELEGRAM_*` secrets)
- Full Chromium Headless Shell + Three.js render (runs on GitHub Actions `ubuntu-latest` after `npm install`)
