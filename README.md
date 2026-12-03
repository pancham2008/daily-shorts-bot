# PanchamDocs — Daily Mini-Documentary Shorts Bot

![Cost](https://img.shields.io/badge/Cost-%E2%82%B90%20Free%20Stack-brightgreen)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![Automation](https://img.shields.io/badge/GitHub%20Actions-Automated-2088FF)
![Channel](https://img.shields.io/badge/YouTube-@PanchamDocs-FF0000)

> **Autonomous ₹0 Netflix-Style 3D Facts & Mini-Documentary YouTube Shorts Engine**

Part of the **Master Empire CEO v6.0** autonomous multi-channel YouTube ecosystem — engineered to run **100% on ₹0 free-tier infrastructure** with zero manual video editing.

## Architecture & Pipeline

```text
Cloudflare Exact-Time Trigger (0s delay)
        │
        ▼
  1. Read CEO v6.0 Directives & 8-Niche Competitor Radar (config/ceo_directives.json)
        │
        ▼
  2. AI Script & Retention Engine (Gemini Primary → Groq Auto-Fallback)
        │
        ▼
  3. Audio & Visual Synthesis (Microsoft Edge-TTS (`en-US-BrianMultilingualNeural`))
        │
        ▼
  4. Automated Video Assembly & Quality Check (1080p FFmpeg / Remotion)
        │
        ▼
  5. YouTube Data API v3 Upload + Telegram Preview + Auto-Memory Commit
```

## Key Features

- Kallaway Four-S Hook → Lock-In Zone → 20s Rehook → Direct CTA documentary structure
- Multi-agent Scene Director, Quality Manager & Visual Evolution memory
- 5 dynamic per-episode color moods to prevent visual repetition
- Gemini-first → Groq auto-fallback LLM router with zero paid APIs
- Connected to Master Empire CEO v6.0 (`config/ceo_directives.json` + Competitor Outlier Radar)

## Technical Stack (₹0 Free Tier)

| Component | Implementation |
| --- | --- |
| **YouTube Channel** | `@PanchamDocs` |
| **Schedule** | Daily at 6:15 PM IST (Exact-Time Cloudflare Cron Trigger) |
| **Voice / Audio** | Microsoft Edge-TTS (`en-US-BrianMultilingualNeural`) |
| **Visual Pipeline** | Fast-Cut 2.5D Living Photo + 5-Mood Per-Episode Color Grading + FFmpeg 1080×1920 |
| **Compute** | GitHub Actions (`ubuntu-latest`) |
| **Orchestration** | Master Empire CEO v6.0 + Cloudflare Cron Watchdog |

## Required Repository Secrets

All credentials are stored strictly in **GitHub Actions Encrypted Secrets** (never committed to code):

| Secret Name | Purpose |
| --- | --- |
| `GEMINI_API_KEY / GROQ_API_KEY` | Primary & fallback free LLM keys |
| `CF_ACCOUNT_ID / CF_API_TOKEN` | Cloudflare Workers AI scene generation |
| `YOUTUBE_CLIENT_ID / SECRET / REFRESH_TOKEN` | YouTube Data API v3 OAuth 2.0 |
| `TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID` | Status & preview alerts |

## Running Manually or Testing Locally

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python main.py --dry-run
```

To run on GitHub Actions without publishing, trigger **Actions → Run workflow** with `dry_run: true`.

## Security & Governance

- Zero hardcoded API keys, tokens, or credentials in repository history.
- Respects Master Empire CEO v6.0 **Emergency STOP** and **Zero-Cost ₹0 Guardrails**.
- Automated `git pull --rebase --autostash` prevents concurrent memory commit conflicts.

## License

MIT License — built for autonomous, zero-cost AI media engineering.
