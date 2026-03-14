# Scripts

- **dev_server.py** – Dev webserver: serves static files (default: `systems/admin-dashboard`) and opens the default browser. Run from repo root: `python scripts/dev_server.py [port] [directory]`. Use `--no-open` to skip opening the browser.
- **deploy.sh** – Deploy entrypoint: load prod/staging env, install deps, start or stop the API.
  - `./scripts/deploy.sh [prod|staging] [--install-only | --start | --stop]`
  - Default: `prod`, `--start` (starts uvicorn in background; PID in `.deploy-api.pid`, logs in `logs/api.log`).
  - Ensures `configs/prod.env` exists (copies from `dev.env.example` if missing). For production, use systemd or your process manager if you prefer.
- **backup.sh**, **migrate-db.sh** – Add as needed.
