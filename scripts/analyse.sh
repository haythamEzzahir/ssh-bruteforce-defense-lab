#!/bin/bash
# Before/after report from a raw auth.log export. Works without the backend.
# Usage: ./scripts/analyse.sh logs/auth_scenario_A.log > logs/report_A.txt
LOG="$1"
if [ -z "$LOG" ] || [ ! -f "$LOG" ]; then
  echo "Usage: $0 <auth.log>" >&2
  exit 1
fi

# One line per "Failed password" log line: "<attempts> <ip> <user>".
# rsyslog folds identical lines (hydra reuses SSH connections) into
# "message repeated N times: [ Failed password ... ]", which counts as N attempts.
failed() {
  awk '/Failed password for / {
    n = 1
    if (match($0, /message repeated [0-9]+ times/)) {
      split(substr($0, RSTART, RLENGTH), w, " ")
      n = w[3]
    }
    rest = substr($0, index($0, "Failed password for ") + 20)
    sub(/^invalid user /, "", rest)
    split(rest, f, " ")            # f[1]=user f[2]="from" f[3]=ip
    print n, f[3], f[1]
  }' "$LOG"
}

# Sum the attempts by column $1 (2 = ip, 3 = user): "<count> <key>", biggest first.
sum_by() {
  awk -v col="$1" '{ s[$col] += $1 } END { for (k in s) print s[k], k }' \
    | sort -k1,1nr -k2,2 | grep . || echo "none"
}

# Epoch seconds of a log line (RFC 3339 "2026-12-15T10:30:00.1+01:00" or "Dec 15 10:30:00").
epoch() {
  local ts
  ts=$(awk '{ if ($1 ~ /^[0-9][0-9][0-9][0-9]-/) print $1; else print $1, $2, $3 }' <<<"$1")
  date -d "$ts" +%s 2>/dev/null
}

echo "# Brute-force report: $LOG"
echo
echo "== Total failed attempts =="
failed | awk '{ s += $1 } END { print s + 0 }'

echo
echo "== Top attacking IPs =="
failed | sum_by 2

echo
echo "== Targeted usernames =="
failed | sum_by 3

echo
echo "== Successful logins (password found?) =="
grep "Accepted password for " "$LOG" \
  | awk '{ rest = substr($0, index($0, "Accepted password for ") + 22)
           split(rest, f, " "); print f[1], "from", f[3] }' \
  | sort | uniq -c | awk '{ $1 = $1; print }' | grep . || echo "none"

echo
echo "== First and last failed attempt =="
first=$(grep -m1 "Failed password for " "$LOG")
last=$(grep "Failed password for " "$LOG" | tail -n 1)
if [ -n "$first" ]; then
  echo "$first"
  echo "$last"
  start=$(epoch "$first")
  end=$(epoch "$last")
  if [ -n "$start" ] && [ -n "$end" ]; then
    echo "Duration: $((end - start)) s"
  fi
else
  echo "none"
fi

echo
echo "== Account lockouts (pam_faillock) =="
grep -i "faillock" "$LOG" | grep -i "locked" || echo "none found"
