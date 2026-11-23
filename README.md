# PanchamDocs — Autonomous AI YouTube Shorts Factory (`daily-shorts-bot` v2)

A **₹0 (zero-cost)**, fully automated YouTube Shorts pipeline for **@PanchamDocs**, built to run daily at **6:00 AM IST** (`00:30 UTC`) on **GitHub Actions** and managed 100% from an Android phone (**Samsung Galaxy A17 5G**).

## Architecture Overview

1. **Moderated Comment Manager (`src/reply_comments.py`)** — Fetches recent comments, filters spam & high-risk messages, extracts genuine viewer questions, and posts concise replies.
2. **Self-Improving AI Manager (`src/analyze_performance.py`)** — Tracks real YouTube metrics (distinguishing unavailable metrics from `0`), applies an 80/20 winner-exploit strategy across 5 niches, triggers Viral Part-2 Shorts (`>= 2x` avg views), and evolves `strategy_memory.json`.
3. **5-Category USA Trending RSS Engine (`src/fetch_trending.py`)** — Scores fresh USA consumer/retail/tech/travel headlines by publisher credibility, keyword relevance, and freshness while preventing duplicate topics.
4. **Source-Grounded Script & 10-Scene Storyboard (`src/generate_script.py`)** — Uses Groq Free Tier (`openai/gpt-oss-120b` / `20b`) to write 115–140 word scripts with 2s hooks, concrete dollar figures, factual source citations, and a 10-scene 3D storyboard ending in `cta_finale`.
5. **Neural Voiceover & Karaoke Captions (`src/generate_voice.py`)** — Free `edge-tts` American English neural voice with sentence-boundary clean word timings and dollar/keyword emphasis.
6. **Remotion + Three.js 3D Engine (`remotion/`, `src/render_video.py`)** — Renders 1080×1920 30fps 3D WebGL Shorts on GitHub Actions CPU (`--gl=swangle`) with real 3D phone UI textures, proportional bars, contract stamp, bright 3-point + rim lighting, dynamic camera choreography, sidechain-ducked BGM with a 0.35s twist silence drop, and per-scene SFX.
7. **Safe Delayed Publishing (`src/upload_youtube.py`)** — Validates the rendered MP4, prevents duplicate same-day uploads, uploads as **Unlisted**, waits **12 minutes** for YouTube HD processing & checks, verifies `processingStatus`, and flips to **Public**.

## Required GitHub Secrets

Add these in **Repository → Settings → Secrets and variables → Actions** (see `.env.example`):

- `GEMINI_API_KEY` — Your Groq Free Tier API key (`gsk_...`)
- `YOUTUBE_CLIENT_ID` — Google Cloud OAuth 2.0 Web Client ID
- `YOUTUBE_CLIENT_SECRET` — Google Cloud OAuth 2.0 Client Secret
- `YOUTUBE_REFRESH_TOKEN` — Persistent OAuth Refresh Token (`youtube.force-ssl` scope, consent screen set to **In Production**)
- `TELEGRAM_BOT_TOKEN` *(optional)* — For morning digest & failure alerts
- `TELEGRAM_CHAT_ID` *(optional)* — Your Telegram chat ID

## Local Testing

```bash
python -m unittest discover -s tests -v
python main.py --dry-run
```
