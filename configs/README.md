# Configs

Environment configs for the Social Media AI Content System.

- **dev.env.example** – Template; copy to `dev.env` and fill in API keys and tokens.
- **dev.env**, **staging.env**, **prod.env** – Actual env files (gitignored). Never commit real secrets.

Load with: `source configs/dev.env` or use `boot/env-loader.sh dev`.
