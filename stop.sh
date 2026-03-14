#!/usr/bin/env bash
# Stop all Gemtest processes: API (port 5000) and dashboard (port 8000).
# Run from repo root: ./stop.sh

set -e
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# Get PID(s) listening on port (lsof or ss+proc)
get_pids_on_port() {
  local port=$1
  if command -v lsof &>/dev/null; then
    lsof -ti ":$port" 2>/dev/null || true
    return
  fi
  if command -v ss &>/dev/null; then
    ss -tlnp 2>/dev/null | grep -E ":$port\s" | sed -n 's/.*pid=\([0-9]*\).*/\1/p' | sort -u
  fi
}

stop_port() {
  local port=$1
  local name=$2
  local pids
  pids=$(get_pids_on_port "$port")
  if [[ -n "$pids" ]]; then
    echo "Stopping $name (port $port, PID(s): $pids)..."
    for pid in $pids; do
      kill -TERM "$pid" 2>/dev/null || true
    done
    sleep 2
    pids=$(get_pids_on_port "$port")
    if [[ -n "$pids" ]]; then
      for pid in $pids; do
        kill -9 "$pid" 2>/dev/null || true
      done
    fi
    echo "  Stopped."
  else
    echo "Nothing running on port $port ($name)."
  fi
}

echo "=== Stopping Gemtest ==="
stop_port 5000 "API (uvicorn)"
stop_port 8000 "Dashboard (dev server)"
echo "=== Done ==="
