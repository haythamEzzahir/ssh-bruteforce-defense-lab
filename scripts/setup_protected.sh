#!/bin/bash
# P1 Step 4 — Scenario B: install ALL protection layers + event reporting.
# Run on the target VM, from the repo root:
#     sudo bash scripts/setup_protected.sh
# Optional, to write the backend address/key at the same time:
#     sudo API_URL=http://BACKEND_IP:8000/events API_KEY=shared-secret bash scripts/setup_protected.sh
#
# Layers installed, in order:
#   1. PAM faillock account lockout   (config/faillock.conf)
#   2. fail2ban + ban-notifier action (config/jail.local, notify_backend.conf)
#   3. SSH hardening                  (config/hardening.conf)
#   + the event shipper service       (scripts/event_shipper.py)
# ⚠️ KEEP A ROOT SESSION OPEN while this runs. Backups (.bak) are kept.
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Re-running with sudo..."
  exec sudo "$0" "$@"
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
CONFIG_DIR="$REPO_ROOT/config"
[ -f "$CONFIG_DIR/faillock.conf" ] || {
  echo "ERROR: config/ not found next to this script. Run it from the repo root:" >&2
  echo "  sudo bash scripts/setup_protected.sh" >&2
  exit 1
}

echo "== Installing fail2ban =="
apt-get update
apt-get install -y fail2ban python3

echo "== Layer 1: PAM faillock (lock account after 3 failures) =="
cp -n /etc/security/faillock.conf /etc/security/faillock.conf.bak || true
cp -n /etc/pam.d/common-auth /etc/pam.d/common-auth.bak || true
cp -n /etc/pam.d/common-account /etc/pam.d/common-account.bak || true
install -m 644 "$CONFIG_DIR/faillock.conf" /etc/security/faillock.conf

# Insert the 4 faillock lines where pam_unix.so was (only if not already done).
if ! grep -q "pam_faillock.so preauth" /etc/pam.d/common-auth; then
  awk '/pam_unix\.so/ && !done {
         print "auth    required      pam_faillock.so preauth";
         print "auth    [success=1 default=ignore]  pam_unix.so nullok";
         print "auth    [default=die] pam_faillock.so authfail";
         print "auth    sufficient    pam_faillock.so authsucc";
         done=1; next
       } { print }' /etc/pam.d/common-auth > /tmp/common-auth.new
  cat /tmp/common-auth.new > /etc/pam.d/common-auth
  echo "  common-auth updated."
else
  echo "  common-auth already contains pam_faillock (skipped)."
fi
grep -q "pam_faillock.so" /etc/pam.d/common-account \
  || echo "account    required    pam_faillock.so" >> /etc/pam.d/common-account
faillock --user utilisateur_faible --reset || true

echo "== Backend address/key (/opt/bruteforce/backend.env) =="
mkdir -p /opt/bruteforce
if [ -n "${API_URL:-}" ] && [ -n "${API_KEY:-}" ]; then
  printf 'API_URL=%s\nAPI_KEY=%s\n' "$API_URL" "$API_KEY" > /opt/bruteforce/backend.env
  chmod 600 /opt/bruteforce/backend.env
  echo "  written from API_URL/API_KEY passed to this script."
elif [ ! -f /opt/bruteforce/backend.env ]; then
  install -m 600 "$CONFIG_DIR/backend.env.example" /opt/bruteforce/backend.env
  echo "  *** EDIT /opt/bruteforce/backend.env NOW with P3's real IP + key, then:"
  echo "        sudo systemctl restart event-shipper"
fi

echo "== Event shipper service (failed_login / lockout events) =="
install -m 755 "$SCRIPT_DIR/event_shipper.py" /opt/bruteforce/event_shipper.py
install -m 755 "$SCRIPT_DIR/send_event.py" /opt/bruteforce/send_event.py
install -m 644 "$CONFIG_DIR/event-shipper.service" /etc/systemd/system/event-shipper.service
systemctl daemon-reload
systemctl enable --now event-shipper || echo "  shipper not started yet — fix backend.env first (see above)."

echo "== Layer 2: fail2ban jail + notify action (ban events) =="
install -m 644 "$CONFIG_DIR/notify_backend.conf" /etc/fail2ban/action.d/notify_backend.conf
cp -n /etc/fail2ban/jail.local /etc/fail2ban/jail.local.bak || true
install -m 644 "$CONFIG_DIR/jail.local" /etc/fail2ban/jail.local
systemctl enable --now fail2ban || true
systemctl restart fail2ban

echo "== Layer 3: SSH hardening =="
install -m 644 "$CONFIG_DIR/hardening.conf" /etc/ssh/sshd_config.d/00-bruteforce-hardening.conf
sshd -t
systemctl restart ssh || systemctl restart sshd

echo
echo "================ PROTECTION INSTALLED ================"
echo "Check:  sudo fail2ban-client status sshd"
echo "Check:  sudo journalctl -u event-shipper --no-pager -n 20"
echo "Test (from P2's machine or a second terminal): 3 wrong passwords,"
echo "then faillock --user utilisateur_faible  (account should be locked)"
echo "and fail2ban-client status sshd          (P2's IP should be banned)."
echo "Reset:  sudo faillock --user utilisateur_faible --reset"
echo "        sudo fail2ban-client set sshd unbanip <P2_IP>"
echo "When the test passes, take a VirtualBox snapshot: 'protected'."
