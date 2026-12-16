#!/bin/bash
# P1 Step 5 helper — export the evidence after a scenario run.
# Usage:
#   sudo bash scripts/export_logs.sh A     # after the unprotected attack
#   sudo bash scripts/export_logs.sh B     # after the protected attack
# Produces (in logs/): auth_scenario_A.log / auth_scenario_B.log and banned.txt
set -uo pipefail

SCENARIO="${1:-}"
case "$SCENARIO" in
  A) OUT="auth_scenario_A.log" ;;
  B) OUT="auth_scenario_B.log" ;;
  *) echo "Usage: sudo bash scripts/export_logs.sh A|B" >&2; exit 1 ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
mkdir -p "$REPO_ROOT/logs"

if [ "$(id -u)" -ne 0 ]; then
  echo "Re-running with sudo..."
  exec sudo "$0" "$@"
fi

cp /var/log/auth.log "$REPO_ROOT/logs/$OUT"
{
  echo "== fail2ban-client status sshd (scenario $SCENARIO) =="
  fail2ban-client status sshd || echo "(fail2ban not running / jail not active)"
  echo
  echo "== firewall ban rule =="
  iptables -L f2b-sshd -n 2>/dev/null || nft list ruleset 2>/dev/null | grep -i -A2 -B2 f2b || echo "(no iptables/nft f2b rule found)"
} > "$REPO_ROOT/logs/banned.txt"

echo "Wrote: logs/$OUT  and  logs/banned.txt"
echo "Now commit and push them (P3 needs them for analyse.sh + the report)."
