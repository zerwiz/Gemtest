#!/usr/bin/env bash
# Start the dev server (dashboard) and open the browser.
# From repo root: ./start.sh
set -e
cd "$(dirname "$0")"
exec python3 scripts/dev_server.py
