#!/bin/bash
# Run on the Ubuntu TARGET server (Scenario B - protected).
# Requires scripts/config files from this repo copied to /opt/bruteforce and /etc as noted.
set -euo pipefail

API_URL="${API_URL:-http://BACKEND_IP:8000/events}"
API_KEY="${API_KEY:-change-me}"

apt update
apt install -y openssh-server fail2ban python3 curl rsyslog

# --- PAM lockout (faillock) ---
cat > /etc/security/faillock.conf <<'EOF'
deny = 3
unlock_time = 120
fail_interval = 900
EOF

# common-auth: insert faillock around pam_unix (idempotent-ish simple form)
if ! grep -q "pam_faillock.so preauth" /etc/pam.d/common-auth; then
  cp -n /etc/pam.d/common-auth /etc/pam.d/common-auth.bak || true
  sed -i '/pam_unix.so/i auth    required      pam_faillock.so preauth' /etc/pam.d/common-auth
  sed -i 's/^\(auth.*pam_unix.so.*\)$/auth    [success=1 default=ignore] pam_unix.so nullok\nauth    [default=die] pam_faillock.so authfail\nauth    sufficient    pam_faillock.so authsucc/' /etc/pam.d/common-auth
fi
if ! grep -q "pam_faillock.so" /etc/pam.d/common-account; then
  cp -n /etc/pam.d/common-account /etc/pam.d/common-account.bak || true
  echo "account required pam_faillock.so" >> /etc/pam.d/common-account
fi

# --- fail2ban ---
mkdir -p /opt/bruteforce
cp -f "$(dirname "$0")/send_event.py" /opt/bruteforce/send_event.py
chmod +x /opt/bruteforce/send_event.py

cat > /etc/fail2ban/action.d/notify_backend.conf <<EOF
[Definition]
actionstart =
actionstop  =
actioncheck =
actionban   = API_URL=${API_URL} API_KEY=${API_KEY} /usr/bin/python3 /opt/bruteforce/send_event.py ban <ip>
actionunban = API_URL=${API_URL} API_KEY=${API_KEY} /usr/bin/python3 /opt/bruteforce/send_event.py unban <ip>
EOF

cat > /etc/fail2ban/jail.local <<'EOF'
[sshd]
enabled  = true
maxretry = 3
findtime = 60
bantime  = 600
ignoreip = 127.0.0.1/8
action   = %(action_)s
           notify_backend
EOF

# --- SSH hardening ---
cp -n /etc/ssh/sshd_config /etc/ssh/sshd_config.bak || true
sed -i 's/^#\?MaxAuthTries.*/MaxAuthTries 3/' /etc/ssh/sshd_config
sed -i 's/^#\?LoginGraceTime.*/LoginGraceTime 20/' /etc/ssh/sshd_config
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
grep -q '^MaxAuthTries' /etc/ssh/sshd_config || echo 'MaxAuthTries 3' >> /etc/ssh/sshd_config
grep -q '^LoginGraceTime' /etc/ssh/sshd_config || echo 'LoginGraceTime 20' >> /etc/ssh/sshd_config
grep -q '^PermitRootLogin' /etc/ssh/sshd_config || echo 'PermitRootLogin no' >> /etc/ssh/sshd_config

sshd -t
systemctl restart ssh
systemctl restart fail2ban

echo "Protected server ready. Verify with: fail2ban-client status sshd"
echo "Take a VM snapshot named 'protected'."
