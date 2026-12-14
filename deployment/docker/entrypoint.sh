#!/usr/bin/env bash
# Run the ASGI server as PID 1 so it receives shutdown signals directly.
set -euo pipefail

APP_ROOT="${APP_ROOT:-/app}"
APP_PORT="${APP_PORT:-8080}"

log() { printf '%s [entrypoint] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

run_health() {
  python "${APP_ROOT}/deployment/scripts/health_check.py" --root "${APP_ROOT}" "$@"
}

cmd="${1:-serve}"
case "${cmd}" in
  serve)
    if [ "$#" -gt 0 ]; then shift; fi
    log "starting application (env=${APP_ENV:-production}, port=${APP_PORT})"
    # Check local files and ASGI imports without probing a server not yet started.
    run_health --endpoint "" --quiet
    python -c 'from src.api.platform_api import app; assert app is not None, "FastAPI app unavailable"'
    exec python -m uvicorn src.api.platform_api:app --host 0.0.0.0 --port "${APP_PORT}" "$@"
    ;;
  health)
    run_health --endpoint "${HEALTH_ENDPOINT:-http://127.0.0.1:${APP_PORT}/health}"
    ;;
  shell)
    exec /bin/bash
    ;;
  *)
    log "executing custom command: $*"
    exec "$@"
    ;;
esac
