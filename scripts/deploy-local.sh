#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
mkdir -p .deploy
CURRENT_FILE=".deploy/current-tag"
PREVIOUS_FILE=".deploy/previous-tag"
OLD_TAG=""
if [[ -f "$CURRENT_FILE" ]]; then OLD_TAG="$(cat "$CURRENT_FILE")"; fi
NEW_TAG="$(git rev-parse --short HEAD)"

if [[ -n "$OLD_TAG" ]]; then printf '%s' "$OLD_TAG" > "$PREVIOUS_FILE"; fi
export PAYLINK_TAG="$NEW_TAG"
echo "Building and deploying PayLink image tag: $NEW_TAG"
docker compose build
docker compose up -d

healthy=0
for attempt in $(seq 1 30); do
  if python - <<'PY'
import urllib.request
try:
    urllib.request.urlopen("http://localhost:8000/api/v1/health", timeout=2).read()
except Exception:
    raise SystemExit(1)
PY
  then healthy=1; break; fi
  sleep 2
done

if [[ "$healthy" -ne 1 ]]; then
  echo "New deployment failed its health check; starting rollback." >&2
  if [[ -n "$OLD_TAG" ]]; then
    export PAYLINK_TAG="$OLD_TAG"
    docker compose up -d --no-build
  else
    docker compose down
  fi
  exit 1
fi

if [[ -n "$OLD_TAG" ]]; then printf '%s' "$OLD_TAG" > "$PREVIOUS_FILE"; fi
printf '%s' "$NEW_TAG" > "$CURRENT_FILE"
echo "PayLink deployment is healthy: $NEW_TAG"
