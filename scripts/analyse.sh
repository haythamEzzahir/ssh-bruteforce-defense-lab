#!/bin/bash
# Usage: ./analyse.sh logs/auth_scenario_A.log
LOG="$1"
if [ -z "$LOG" ] || [ ! -f "$LOG" ]; then
  echo "Usage: $0 <auth.log>"; exit 1
fi

echo "== Total failed attempts =="
grep -c "Failed password" "$LOG" || echo 0

echo
echo "== Top attacking IPs =="
grep "Failed password" "$LOG" | grep -oE "from [0-9.]+" | awk '{print $2}' | sort | uniq -c | sort -nr || true

echo
echo "== Targeted usernames =="
grep "Failed password" "$LOG" | grep -oE "for (invalid user )?[a-zA-Z0-9_]+" | sed 's/for //; s/invalid user //' | sort | uniq -c | sort -nr || true

echo
echo "== First and last attempt =="
grep "Failed password" "$LOG" | head -1 || echo "none"
grep "Failed password" "$LOG" | tail -1 || echo "none"

echo
echo "== Account lockouts (pam_faillock) =="
grep -i "faillock" "$LOG" | grep -i "locked" || echo "none found"
