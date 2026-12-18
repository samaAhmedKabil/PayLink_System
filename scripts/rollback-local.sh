#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
PREVIOUS_FILE=".deploy/previous-tag"
if [[ ! -f "$PREVIOUS_FILE" ]]; then echo "No previous deployment tag recorded." >&2; exit 1; fi
PREVIOUS_TAG="$(cat "$PREVIOUS_FILE")"
export PAYLINK_TAG="$PREVIOUS_TAG"
docker compose up -d --no-build
python - <<'PY'
import time, urllib.request
for attempt in range(30):
    try:
        urllib.request.urlopen("http://localhost:8000/api/v1/health", timeout=2).read()
        print("Rollback is healthy.")
        break
    except Exception:
        time.sleep(2)
else:
    raise SystemExit("Rollback health check failed")
PY
printf '%s' "$PREVIOUS_TAG" > .deploy/current-tag
