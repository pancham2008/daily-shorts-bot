# Changelog

## v2.0.0 (2026-11-23) — Complete Audit & Production Hardening

### Added
- `src/utils.py`: Atomic JSON writes with automatic `.bak` backup & corruption recovery, secret-redacting structured logging, exponential backoff retries, and stale temp-file cleanup.
- `tests/test_pipeline.py`: Offline unit & integration test suite covering JSON recovery, secret redaction, RSS scoring, 10-scene storyboard normalization, sentence-clean captions, audio/SFX synthesis, analytics/Part-2 detection, comment moderation, and upload guards.
- `src/upload_youtube.py`: Pre-upload MP4 `ffprobe` validation, same-day duplicate upload guard, 12-minute Unlisted hold, and YouTube `processingDetails.processingStatus` verification before auto-publishing to Public.
- `src/reply_comments.py`: Spam & high-risk moderation classifier plus anti-robotic duplicate reply guard.
- `src/fetch_trending.py`: 5-category USA RSS feed routing with publisher credibility tiering, freshness decay, relevance scoring, and source URL preservation.
- `remotion/src/Scene3D.tsx`: Dynamic camera choreography (`zoom_in`, `zoom_out`, `pan_left`, `pan_right`), grounded studio floor disc, bright 3-point + hemisphere rim lighting, CanvasTexture 3D phone UI, contract stamp, proportional 3D bars, digital lock, year stack, and 3D Subscribe CTA finale.
- `remotion/src/MoneyTrapShort3D.tsx`: Dollar/keyword emphasis styling in karaoke captions and sentence-synced scene cuts.
- `.github/workflows/daily_short.yml`: `pip` & `npm` caching, `concurrency` lock, `timeout-minutes: 45`, automated test step, and debug artifact upload on dry-run/failure.
- `.env.example`, `README.md`, `SETUP_ANDROID.md`, `UPGRADE_REPORT.md`.

### Changed
- `config.json`: Updated `fps` to `30`, `voice_rate` to `+6%`, `3DAnimation` tag, added `unlisted_wait_minutes: 12`, `gl_renderer: "swangle"`, and `comment_moderation` settings.
- `requirements.txt`: Removed unused `pillow` dependency and optional `google-genai` bloat for faster GitHub Actions setup.
- `src/analyze_performance.py`: Explicitly separates `metrics_status: "unavailable"` from actual `0` views and incorporates engagement rate into scoring.

### Fixed
- Eliminated `scopes=` override in `src/upload_youtube.py` so `youtube.force-ssl` refresh tokens work seamlessly across upload, status update, analytics, and comments.
- Preserved `--gl=swangle` across both `src/render_video.py` and `remotion/remotion.config.ts` for reliable GPU-less GitHub Actions 3D WebGL rendering.
