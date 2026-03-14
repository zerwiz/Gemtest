#!/usr/bin/env bash
# One-time setup: install dependencies and prepare config/dirs.
# Run from repo root: ./setup.sh

set -e
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "=== Gemtest setup ==="

# 1. Python 3
if ! command -v python3 &>/dev/null; then
  echo "Error: python3 not found. Install Python 3.10+ and re-run." >&2
  exit 1
fi
PYTHON_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "Python: $PYTHON_VERSION"

# 2. Social content service venv + deps
SERVICE_DIR="$ROOT_DIR/systems/social-content-service"
if [[ ! -d "$SERVICE_DIR" ]]; then
  echo "Error: $SERVICE_DIR not found." >&2
  exit 1
fi

VENV="$SERVICE_DIR/.venv"
if [[ ! -d "$VENV" ]]; then
  echo "Creating venv at $VENV..."
  python3 -m venv "$VENV"
fi
# shellcheck source=/dev/null
source "$VENV/bin/activate"
echo "Installing social-content-service dependencies..."
pip install -q --upgrade pip
pip install -r "$SERVICE_DIR/requirements.txt"
echo "  Done."

# 3. Scheduler (optional)
SCHEDULER_DIR="$ROOT_DIR/systems/scheduler"
if [[ -d "$SCHEDULER_DIR" ]] && [[ -f "$SCHEDULER_DIR/requirements.txt" ]]; then
  echo "Installing scheduler dependencies..."
  pip install -r "$SCHEDULER_DIR/requirements.txt"
  echo "  Done."
fi

deactivate 2>/dev/null || true

# 4. Config: copy example if no dev.env
CONFIGS_DIR="$ROOT_DIR/configs"
if [[ ! -f "$CONFIGS_DIR/dev.env" ]]; then
  if [[ -f "$CONFIGS_DIR/dev.env.example" ]]; then
    cp "$CONFIGS_DIR/dev.env.example" "$CONFIGS_DIR/dev.env"
    echo "Created $CONFIGS_DIR/dev.env from example. Edit it and add your API keys."
  else
    echo "No configs/dev.env.example found; skipping config copy."
  fi
else
  echo "Config already exists: configs/dev.env"
fi

# 5. Data dirs (for DB, generated images, videos)
for dir in "$SERVICE_DIR/data" "$SERVICE_DIR/data/generated" "$SERVICE_DIR/data/videos" "$SERVICE_DIR/drafts"; do
  if [[ ! -d "$dir" ]]; then
    mkdir -p "$dir"
    echo "Created $dir"
  fi
done

echo ""
echo "=== Setup complete ==="
echo ""
echo "Next steps:"
echo "  1. Edit configs/dev.env and set at least GOOGLE_API_KEY (see configs/dev.env.example)."
echo "  2. Start the API:"
echo "       source configs/dev.env"
echo "       cd systems/social-content-service && source .venv/bin/activate && uvicorn api:app --reload --port 5000"
echo "  3. In another terminal, start the dashboard:"
echo "       ./start.sh"
echo ""
echo "See README.md for full first-time flow and publishing options."
