# Onlystaph — Daily Slideshow Agent

A personal tool that turns a local photo library into TikTok photo slideshows and sends them to your TikTok inbox as **drafts**. Nothing is posted automatically: you open each draft in the TikTok app, edit it and publish it yourself.

## How it works

1. **Catalog**: new photos in `photos/` are resized to TikTok's 1080p limit, uploaded to an S3-compatible bucket (for example Cloudflare R2), and described by Claude.
2. **Plan**: Claude picks photos, order, caption and hashtags for each slideshow, following `brief.txt` and, if present, `style_notes.txt`. It rotates photos so the feed doesn't get repetitive.
3. **Send**: each slideshow goes to your TikTok inbox through the Content Posting API (`PHOTO`, `MEDIA_UPLOAD`, `PULL_FROM_URL`).

## Setup

1. Install dependencies:

   macOS / Linux:
   ```
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
   Windows (PowerShell):
   ```
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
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

On Windows, replace `.venv/bin/python` with `.venv\Scripts\python.exe` in every command in this README.

## Usage

```
.venv/bin/python run_daily.py --dry-run      # plan only, nothing sent
.venv/bin/python run_daily.py --count 3      # send 3 drafts to your inbox
```

### Learn from other creators (optional)

Put screenshots of slideshows you like in `references/` (see [references/README.md](references/README.md)), then run:
```
.venv/bin/python study_references.py
```
It writes `style_notes.txt`, which the planner uses on every run.

## Run it daily

Each option below runs the job at 9:00 every day, and runs a missed job when the computer is back on. Plain cron skips missed runs, so it only suits a machine that's always on. Create the log folder first:
```
mkdir logs
```

<details>
<summary><b>macOS (launchd)</b></summary>

Save this as `~/Library/LaunchAgents/com.onlystaph.daily.plist`, replacing `/path/to/TikTok_Daily_Agent` with your project folder:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.onlystaph.daily</string>
    <key>ProgramArguments</key>
    <array>
        <string>/path/to/TikTok_Daily_Agent/.venv/bin/python</string>
        <string>run_daily.py</string>
        <string>--count</string>
        <string>3</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/path/to/TikTok_Daily_Agent</string>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>9</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/path/to/TikTok_Daily_Agent/logs/run_daily.log</string>
    <key>StandardErrorPath</key>
    <string>/path/to/TikTok_Daily_Agent/logs/run_daily.log</string>
</dict>
</plist>
```

| Task | Command |
|---|---|
| Turn it on | `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.onlystaph.daily.plist` |
| Run it now | `launchctl kickstart gui/$(id -u)/com.onlystaph.daily` |
| Turn it off | `launchctl bootout gui/$(id -u)/com.onlystaph.daily` |
| Change the time or count | Edit the plist, then turn it off and on again |

</details>

<details>
<summary><b>Linux (systemd timer)</b></summary>

Save as `~/.config/systemd/user/onlystaph.service`:
```ini
[Unit]
Description=Onlystaph daily slideshow drafts

[Service]
Type=oneshot
WorkingDirectory=/path/to/TikTok_Daily_Agent
ExecStart=/path/to/TikTok_Daily_Agent/.venv/bin/python run_daily.py --count 3
StandardOutput=append:/path/to/TikTok_Daily_Agent/logs/run_daily.log
StandardError=append:/path/to/TikTok_Daily_Agent/logs/run_daily.log
```

Save as `~/.config/systemd/user/onlystaph.timer`:
```ini
[Unit]
Description=Run Onlystaph daily at 9:00

[Timer]
OnCalendar=*-*-* 09:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

| Task | Command |
|---|---|
| Turn it on | `systemctl --user daemon-reload && systemctl --user enable --now onlystaph.timer` |
| Keep it running when logged out | `loginctl enable-linger $USER` |
| Run it now | `systemctl --user start onlystaph.service` |
| Turn it off | `systemctl --user disable --now onlystaph.timer` |
| Check the schedule | `systemctl --user list-timers` |

</details>

<details>
<summary><b>Windows (Task Scheduler)</b></summary>

In PowerShell, replacing `C:\path\to\TikTok_Daily_Agent` with your project folder:
```powershell
$dir = "C:\path\to\TikTok_Daily_Agent"
$action = New-ScheduledTaskAction -Execute "cmd.exe" `
  -Argument "/c cd /d $dir && .venv\Scripts\python.exe run_daily.py --count 3 >> logs\run_daily.log 2>&1"
$trigger = New-ScheduledTaskTrigger -Daily -At 9am
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName "OnlystaphDaily" -Action $action -Trigger $trigger -Settings $settings
```

| Task | Command |
|---|---|
| Run it now | `Start-ScheduledTask -TaskName "OnlystaphDaily"` |
| Turn it off | `Unregister-ScheduledTask -TaskName "OnlystaphDaily"` |
| Change the time or count | Run `Unregister-ScheduledTask`, then register it again |

</details>

Check the last runs in `logs/run_daily.log` on any system.

## Files

| File | Purpose |
|---|---|
| `run_daily.py` | Entry point: catalog, plan, send |
| `catalog.py` | Photo resizing, upload, Claude descriptions, SQLite |
| `agent.py` | Claude slideshow planner |
| `tiktok.py` | TikTok Content Posting API client |
| `auth_once.py` | One-time TikTok login |
| `study_references.py` | Learns slideshow patterns from reference screenshots |
| `config.py` | Settings loaded from `.env` |

Secrets (`.env`, `tiktok_tokens.json`), the local database, the photo library, reference screenshots and logs are excluded from git.
