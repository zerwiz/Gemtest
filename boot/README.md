# Boot

Entry point for the Social Media AI Content System.

- **main.sh** – Loads env (if `configs/<env>.env` exists), installs service deps, runs `systems/social-content-service/run.py`. Usage: `./boot/main.sh [dev|staging|prod] [--draft-only] [--product-id ID] ...`
- **env-loader.sh** – Sources `configs/<env>.env`. Usage: `source boot/env-loader.sh dev`
- **services.yaml** – List of services (for reference / future tooling).
