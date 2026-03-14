# Systemd units (Option A – scheduler)

Timer + oneshot service to run **draft-only** or **publish** on a schedule.

## Setup

1. Replace `%ROOT%` in `social-content-draft.service` with your repo root, e.g. `/home/you/Gemtest`:
   ```bash
   sed "s|%ROOT%|$(pwd)|g" infra/systemd/social-content-draft.service
   ```
   Or copy the file and edit `WorkingDirectory` and `ExecStart`/`ExecStartPre` to use the real path.

2. Install (as root or with sudo):
   ```bash
   sudo cp infra/systemd/social-content-draft.service /etc/systemd/system/
   sudo cp infra/systemd/social-content-draft.timer  /etc/systemd/system/
   sudo sed -i "s|%ROOT%|$(pwd)|g" /etc/systemd/system/social-content-draft.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now social-content-draft.timer
   ```

3. Check:
   ```bash
   systemctl list-timers social-content-draft.timer
   journalctl -u social-content-draft.service -f
   ```

## Optional: publish job

Duplicate the service and timer for “publish” (no `--draft-only`): e.g. `social-content-publish.service` and `social-content-publish.timer` with `OnCalendar=*-*-* 10:00:00` and `ExecStart=... run.py` (no `--draft-only`).

## Rate limits

Respect platform limits (see docs/TODO.md). Typical: 1–2 posts per day per platform.
