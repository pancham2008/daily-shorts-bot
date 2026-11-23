# Android-Only Update & Setup Guide (Samsung Galaxy A17 5G)

Manage and update `daily-shorts-bot` completely from your phone using **Google Chrome (Desktop Site)** and **Samsung My Files**.

## Updating Your Existing GitHub Repo with `daily-shorts-bot-v2.zip`

1. Download `daily-shorts-bot-v2.zip` and extract it in **Samsung My Files**.
2. Open Chrome → enable **Desktop site** → open `https://github.com/panchamsupanekar/daily-shorts-bot`.
3. **Root files:** Click **Add file → Upload files** and upload `main.py`, `config.json`, `requirements.txt`, `.env.example`, `.gitignore`, `README.md`, `SETUP_ANDROID.md`, `CHANGELOG.md`, `UPGRADE_REPORT.md` → **Commit changes**.
4. **`src/` folder:** Open `src/` → **Add file → Upload files** → upload all files inside `daily-shorts-bot-v2/src/` (including the new `utils.py`) → **Commit changes**.
5. **`remotion/` & `remotion/src/`:**
   - Open `remotion/` → upload `package.json`, `remotion.config.ts`, `tsconfig.json`.
   - Open `remotion/src/` → upload `index.ts`, `Root.tsx`, `Scene3D.tsx`, `MoneyTrapShort3D.tsx`.
6. **`tests/` folder:** From repo root, click **Add file → Create new file**, type `tests/test_pipeline.py`, paste the file content (or upload via folder drag if supported) → **Commit changes**.
7. **Workflow file (`.github/workflows/daily_short.yml`):**
   - Android hides `.github` folders in file pickers. Instead, open `.github/workflows/daily_short.yml` directly in GitHub Chrome, tap the **Edit (pencil)** icon, replace the YAML with the updated v2 workflow from `daily-shorts-bot-v2/.github/workflows/daily_short.yml`, and tap **Commit changes**.
8. **Verify:** Go to **Actions → Daily Zero-Cost 3D YouTube Short (v2) → Run workflow** with `dry_run = true` first to verify tests + 3D render, then run live!

> **Keep Your Existing Memory:** Do NOT overwrite `used_topics.json`, `video_history.json`, `strategy_memory.json`, or `replied_comments.json` if your live repo already has history you want to keep.
