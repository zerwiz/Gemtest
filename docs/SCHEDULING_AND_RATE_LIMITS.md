# Scheduling and Rate Limits

## Recommended cadence

- **1–2 posts per day per platform** is a safe default to avoid hitting API limits and to keep content quality manageable.
- Prefer **draft-only** on a schedule (e.g. daily at 9am), then **review in the dashboard** and publish manually. That gives you a human-in-the-loop.
- If you automate publish (no review), use the same 1–2/day cadence and monitor platform dashboards for limit errors.

## Platform rate limits (reference)

Check each platform’s current API docs for up-to-date limits.

- **Meta / Instagram:** Graph API has rate limits per app and per user; App Review may impose additional constraints. Avoid bursts.
- **X (Twitter):** API v2 has tweet and media limits per 15-min and per day depending on product tier.
- **LinkedIn:** Marketing and Share APIs have rate limits per day; respect 429 responses.

## Options for running on a schedule

1. **Option A – Cron / systemd**  
   - **Cron:** See `scripts/cron.example`; run `boot/main.sh prod --draft-only` or `boot/main.sh prod` at set times.  
   - **Systemd:** Use `infra/systemd/social-content-draft.timer` and `social-content-draft.service`; see `infra/systemd/README.md`.

2. **Option B – Scheduler service**  
   - Configurable cron-style jobs in `systems/scheduler/schedules.yaml`.  
   - Run: `python systems/scheduler/run_scheduler.py`.  
   - See `systems/scheduler/README.md`.

3. **Option C – In-UI schedule builder**  
   - In the dashboard, open **Scheduling** and use **Schedule builder**: add a job (name, type: draft-only or publish, time e.g. 09:00, repeat: daily / weekdays / weekly).  
   - Schedules are stored in the backend database and run by the API process (APScheduler) while the API is up.  
   - Requires the social-content-service API with `USE_SQLITE=1` (default). API: `GET/POST/PUT/DELETE /schedules`.

When you hit a 429 or “rate limit” error, back off (skip the next run or increase the interval) and respect the platform’s Retry-After if provided.
