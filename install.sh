#!/usr/bin/env bash
# Install script: dependencies, venv, config, and data dirs.
# Run from repo root: ./install.sh

set -e
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# Run the main setup (same as setup.sh)
exec "$ROOT_DIR/setup.sh"
