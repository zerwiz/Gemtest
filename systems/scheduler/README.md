# Scheduler (Option B)

Runs **generate draft** or **publish** at configurable cron times (no systemd/cron required). Uses APScheduler.

## Setup

1. Copy config and set your repo root and env:
   ```bash
   cp systems/scheduler/schedules.yaml.example systems/scheduler/schedules.yaml
   # Edit schedules.yaml: set repo_root and env, adjust jobs/schedule.
   ```

2. Install dependencies:
   ```bash
   pip install -r systems/scheduler/requirements.txt
   ```
   Or use the content-service venv: `systems/social-content-service/.venv/bin/pip install -r systems/scheduler/requirements.txt`.

3. Run (from repo root; keeps running until Ctrl+C):
   ```bash
   python systems/scheduler/run_scheduler.py
   ```
   Or from scheduler dir with `PYTHONPATH` set so `systems.social-content-service` is importable if needed; the script runs `run.py` via subprocess so only the config path and repo_root matter.

## Config (schedules.yaml)

- **repo_root:** Path to repo (e.g. `/home/you/Gemtest`).
- **env:** `dev` | `staging` | `prod` (used to load `configs/<env>.env`).
- **jobs:** List of:
  - **name:** Label for the job.
  - **schedule:** Cron: `minute hour day month weekday` (e.g. `0 9 * * *` = 09:00 daily).
  - **command:** `draft-only` (generate draft only) or `publish` (generate and publish).

## Rate limits and cadence

- **Recommended:** 1–2 posts per day per platform to stay under typical API limits.
- **Meta/Instagram:** Check Graph API rate limits and App Review terms.
- **X (Twitter):** See Twitter API v2 rate limits (tweets per day).
- **LinkedIn:** Respect Marketing API limits.
- Prefer **draft-only** on a schedule and publish manually from the dashboard after review.

## Running in production

Run under systemd or a process manager so it restarts on failure. Example unit (oneshot replaced by long-running):

```ini
[Unit]
Description=Social Content Scheduler (Option B)
After=network-online.target

[Service]
Type=simple
WorkingDirectory=/path/to/Gemtest
ExecStart=/path/to/venv/bin/python systems/scheduler/run_scheduler.py
Restart=always
RestartSec=60

[Install]
WantedBy=multi-user.target
```
