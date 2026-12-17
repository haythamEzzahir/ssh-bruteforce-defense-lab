#!/bin/bash
# Backend host (P3, or the VM while P3 is not ready):
# start FastAPI with a separate SQLite database for each scenario.
# Usage: export API_KEY='secret'
#        bash scripts/backend_scenario.sh A|B1|B2 [--reset]
set -euo pipefail

SC="${1:-}"
RESET="${2:-}"
case "$SC" in
  A|B1|B2) ;;
  *) echo "Usage: $0 <A|B1|B2> [--reset]" >&2; exit 2 ;;
esac
if [ -n "$RESET" ] && [ "$RESET" != "--reset" ]; then
  echo "Unknown option: $RESET" >&2
  exit 2
fi
if [ -z "${API_KEY:-}" ]; then
  echo "Set the shared secret first: export API_KEY='your-secret'" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DB="$ROOT/events_${SC}.db"
PIDFILE="$HOME/.bruteforce_backend.pid"
LOG="$HOME/backend_${SC}.log"
PY="${PYTHON:-python3}"

# Stop a backend started by this script OR the manually started VM copy.
for PF in "$HOME/backend.pid" "$PIDFILE"; do
  if [ -f "$PF" ]; then
    OLD_PID="$(cat "$PF")"
    kill "$OLD_PID" >/dev/null 2>&1 || true
  fi
done
sleep 1

if [ "$RESET" = "--reset" ]; then
  rm -f "$DB"
fi

cd "$ROOT"
API_KEY="$API_KEY" EVENTS_DB="$DB" nohup "$PY" -m uvicorn backend.main:app \
  --host 0.0.0.0 --port 8000 > "$LOG" 2>&1 &
echo $! > "$PIDFILE"

CODE=""
for _ in $(seq 1 15); do
  CODE="$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/docs || true)"
  [ "$CODE" = "200" ] && break
  sleep 1
done

if [ "$CODE" != "200" ]; then
  echo "Backend did not start — see $LOG" >&2
  tail -n 20 "$LOG" >&2
  exit 1
fi

echo "Backend scenario $SC ready — DB: $DB"
curl -s http://127.0.0.1:8000/stats/summary
echo
echo "Point the dashboard at: http://<this-host-tailscale-ip>:8000"
