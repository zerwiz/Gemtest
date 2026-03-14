#!/usr/bin/env bash
# Primary bootstrap script for the Social Media AI Content System.
# Ensures env is loaded and dependencies are installed; then can run the service.

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

# Optional first arg: env name (dev|staging|prod). Rest passed to run.py.
case "${1:-dev}" in
  dev|staging|prod) ENV_NAME="$1"; shift ;;
  *)                ENV_NAME="dev" ;;
esac
ENV_FILE="$ROOT_DIR/configs/${ENV_NAME}.env"
if [[ -f "$ENV_FILE" ]]; then
  # shellcheck source=/dev/null
  source "$SCRIPT_DIR/env-loader.sh" "$ENV_NAME"
else
  echo "No config found at $ENV_FILE – using current environment."
fi

SERVICE_DIR="$ROOT_DIR/systems/social-content-service"
if [[ ! -d "$SERVICE_DIR" ]]; then
  echo "Service directory not found: $SERVICE_DIR" >&2
  exit 1
fi

# Use venv if present; otherwise create one to avoid system Python conflicts
VENV="$SERVICE_DIR/.venv"
if [[ ! -d "$VENV" ]]; then
  echo "Creating venv at $VENV..."
  python3 -m venv "$VENV"
fi
# shellcheck source=/dev/null
source "$VENV/bin/activate"
echo "Installing dependencies for social-content-service..."
pip install -q -r "$SERVICE_DIR/requirements.txt"

echo "Ready. Running from $SERVICE_DIR..."
cd "$SERVICE_DIR"
exec python run.py "$@"
