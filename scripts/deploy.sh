#!/usr/bin/env bash
# Deploy script: load prod/staging env, install deps, start or stop the API service.
# Usage: ./scripts/deploy.sh [prod|staging] [--install-only | --start | --stop]
# Default: prod, --start (start API in background). Dashboard: run ./start.sh separately or serve via your web server.
set -e

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
CONFIGS_DIR="$ROOT/configs"
SERVICE_DIR="$ROOT/systems/social-content-service"
VENV="$SERVICE_DIR/.venv"
PID_FILE="$ROOT/.deploy-api.pid"
API_PORT="${PORT:-5000}"

ENV_NAME="${1:-prod}"
case "$ENV_NAME" in
  prod|staging) ;;
  *) echo "Usage: $0 [prod|staging] [--install-only|--start|--stop]" >&2; exit 1 ;;
esac

# Optional second arg
ACTION="${2:---start}"
case "$ACTION" in
  --install-only|--start|--stop) ;;
  *) ACTION="--start" ;;
esac

ENV_FILE="$CONFIGS_DIR/${ENV_NAME}.env"
if [[ ! -f "$ENV_FILE" ]]; then
  if [[ -f "$CONFIGS_DIR/dev.env.example" ]]; then
    echo "No $ENV_FILE found. Copying from dev.env.example – edit and set secrets."
    cp "$CONFIGS_DIR/dev.env.example" "$ENV_FILE"
  else
    echo "No $ENV_FILE and no dev.env.example. Create $ENV_FILE with your config." >&2
    exit 1
  fi
fi

# Load env for this shell (for install/start)
# shellcheck source=/dev/null
source "$ROOT/boot/env-loader.sh" "$ENV_NAME" 2>/dev/null || true
if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck source=/dev/null
  source "$ENV_FILE"
  set +a
fi

install_deps() {
  if [[ ! -d "$SERVICE_DIR" ]]; then
    echo "Service directory not found: $SERVICE_DIR" >&2
    exit 1
  fi
  if [[ ! -d "$VENV" ]]; then
    echo "Creating venv at $VENV..."
    python3 -m venv "$VENV"
  fi
  # shellcheck source=/dev/null
  source "$VENV/bin/activate"
  echo "Installing dependencies..."
  pip install -q -r "$SERVICE_DIR/requirements.txt"
  echo "Dependencies OK."
}

stop_api() {
  if [[ -f "$PID_FILE" ]]; then
    PID=$(cat "$PID_FILE")
    if kill -0 "$PID" 2>/dev/null; then
      kill "$PID" 2>/dev/null || true
      echo "Stopped API (PID $PID)."
    fi
    rm -f "$PID_FILE"
  else
    echo "No PID file at $PID_FILE; API may not be running."
  fi
}

start_api() {
  install_deps
  # shellcheck source=/dev/null
  source "$VENV/bin/activate"
  cd "$SERVICE_DIR"
  export USE_SQLITE="${USE_SQLITE:-1}"
  if [[ "$ACTION" == "--install-only" ]]; then
    echo "Install only; not starting API. Run: $0 $ENV_NAME --start"
    exit 0
  fi
  echo "Starting API on port $API_PORT (env=$ENV_NAME)..."
  mkdir -p "$ROOT/logs"
  nohup uvicorn api:app --host 0.0.0.0 --port "$API_PORT" > "$ROOT/logs/api.log" 2>&1 &
  echo $! > "$PID_FILE"
  echo "API started (PID $(cat "$PID_FILE")). Logs: $ROOT/logs/api.log"
  echo "Dashboard: run ./start.sh from repo root, or point your reverse proxy at port $API_PORT for API and your static server for the dashboard."
}

case "$ACTION" in
  --stop)   stop_api ;;
  --start)  start_api ;;
  --install-only) install_deps; echo "Done. Start with: $0 $ENV_NAME --start" ;;
esac
