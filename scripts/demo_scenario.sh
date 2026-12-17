#!/bin/bash
# P1 target (Ubuntu): put the server into one scenario with a single command.
# Usage: sudo bash scripts/demo_scenario.sh A|B1|B2
# Optional: ATTACKER_IP=... TARGET_USER=... sudo bash scripts/demo_scenario.sh B2
set -euo pipefail

SC="${1:-}"
ATTACKER_IP="${ATTACKER_IP:-100.111.216.88}"
TARGET_USER="${TARGET_USER:-utilisateur_faible}"
FAILLOCK=/etc/security/faillock.conf

case "$SC" in
  A|B1|B2) ;;
  *) echo "Usage: $0 <A|B1|B2>" >&2; exit 2 ;;
esac

if [ "$(id -u)" -ne 0 ]; then
  echo "Run this with sudo." >&2
  exit 1
fi

echo "== Scenario $SC =="

# Unban first, while fail2ban is still reachable.
fail2ban-client set sshd unbanip "$ATTACKER_IP" >/dev/null 2>&1 || true

# Reset the account lock and start with clean logs.
faillock --user "$TARGET_USER" --reset >/dev/null 2>&1 || true
: > /var/log/auth.log
: > /var/log/shipper_fallback.log 2>/dev/null || true

set_deny() {
  if grep -qE '^[[:space:]]*deny[[:space:]]*=' "$FAILLOCK"; then
    sed -i -E "s/^[[:space:]]*deny[[:space:]]*=.*/deny = $1/" "$FAILLOCK"
  else
    echo "deny = $1" >> "$FAILLOCK"
  fi
}

case "$SC" in
  A)   # no account lock, no IP ban
    set_deny 0
    systemctl stop fail2ban
    ;;
  B1)  # account lock only, no IP ban
    set_deny 3
    systemctl stop fail2ban
    ;;
  B2)  # account lock + IP ban
    set_deny 3
    systemctl restart fail2ban
    ;;
esac

systemctl restart event-shipper

echo "deny      : $(grep -E '^[[:space:]]*deny' "$FAILLOCK" || true)"
echo "maxretry  : $(grep -E '^[[:space:]]*maxretry' /etc/fail2ban/jail.local || true)"
echo "bantime   : $(grep -E '^[[:space:]]*bantime' /etc/fail2ban/jail.local || true)"
echo "fail2ban  : $(systemctl is-active fail2ban || true)"
echo "shipper   : $(systemctl is-active event-shipper || true)"
fail2ban-client status sshd 2>/dev/null | grep -E 'Currently banned|Banned IP list' || true
echo "READY — tell P2 to run: bash scripts/attack_scenario.sh $SC"
