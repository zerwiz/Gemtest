#!/usr/bin/env bash
# Load environment config for Social Media AI Content System.
# Usage: source boot/env-loader.sh [dev|staging|prod]

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIGS_DIR="$ROOT_DIR/configs"
ENV_NAME="${1:-dev}"
ENV_FILE="$CONFIGS_DIR/${ENV_NAME}.env"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Env file not found: $ENV_FILE" >&2
  echo "Copy configs/dev.env.example to configs/dev.env and set your keys." >&2
  exit 1
fi

set -a
# shellcheck source=/dev/null
source "$ENV_FILE"
set +a
export ENV_NAME
echo "Loaded config: $ENV_NAME from $ENV_FILE"
