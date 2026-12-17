#!/usr/bin/env bash
# Run backend locally (default key: change-me)
set -euo pipefail
export API_KEY="${API_KEY:-change-me}"
export DB_PATH="${DB_PATH:-events.db}"
exec uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}"
