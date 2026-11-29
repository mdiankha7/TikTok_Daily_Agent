# Onlystaph — Daily Slideshow Agent

A personal tool that turns a local photo library into TikTok photo slideshows and sends them to your TikTok inbox as **drafts**. Nothing is posted automatically: you open each draft in the TikTok app, edit it and publish it yourself.

## How it works

1. **Catalog**: new photos in `photos/` are resized to TikTok's 1080p limit, uploaded to an S3-compatible bucket (for example Cloudflare R2), and described by Claude.
2. **Plan**: Claude picks photos, order, caption and hashtags for each slideshow, following `brief.txt`. It rotates photos so the feed doesn't get repetitive.
3. **Send**: each slideshow goes to your TikTok inbox through the Content Posting API (`PHOTO`, `MEDIA_UPLOAD`, `PULL_FROM_URL`).

## Setup

1. Install dependencies:
   ```
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in:
   - `ANTHROPIC_API_KEY` from console.anthropic.com
   - TikTok app keys from developers.tiktok.com. Add **Login Kit** and **Content Posting API** with the `user.info.basic` and `video.upload` scopes, and set the redirect URI.
   - Bucket credentials and its public URL. Verify that URL prefix in the TikTok Developer Portal under URL properties.
3. Put your photos in `photos/`. Fill in `brief.txt` to describe your style, or save it as `brief.local.txt` (git-ignored, and used first when it exists) to keep it private.
4. Authorize your TikTok account once:
   ```
   .venv/bin/python auth_once.py
   ```

## Usage

```
.venv/bin/python run_daily.py --dry-run      # plan only, nothing sent
.venv/bin/python run_daily.py --count 3      # send 3 drafts to your inbox
```

Run it daily with cron, for example at 9:00 every day:
```
0 9 * * * cd /path/to/TikTok_Daily_Agent && .venv/bin/python run_daily.py --count 3
```

## Files

| File | Purpose |
|---|---|
| `run_daily.py` | Entry point: catalog, plan, send |
| `catalog.py` | Photo resizing, upload, Claude descriptions, SQLite |
| `agent.py` | Claude slideshow planner |
| `tiktok.py` | TikTok Content Posting API client |
| `auth_once.py` | One-time TikTok login |
| `config.py` | Settings loaded from `.env` |

Secrets (`.env`, `tiktok_tokens.json`), the local database and the photo library are excluded from git.
