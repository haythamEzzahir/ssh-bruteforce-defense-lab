#!/bin/bash
# P1 Step 2 — Scenario A: build the UNPROTECTED target server.
# Run on a FRESH Ubuntu VM (VirtualBox), from the repo root:
#     sudo bash scripts/setup_unprotected.sh
# After it finishes: install Tailscale manually (see P1_DEFENDER_GUIDE.md),
# then take a VirtualBox snapshot called "unprotected".
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Re-running with sudo..."
  exec sudo "$0" "$@"
fi

echo "== Installing SSH, Python, curl, rsyslog (rsyslog makes /var/log/auth.log) =="
apt-get update
apt-get install -y openssh-server python3 curl rsyslog

echo "== Creating the weak lab user: utilisateur_faible / soleil1 =="
id utilisateur_faible &>/dev/null || adduser --disabled-password --gecos "" utilisateur_faible
echo "utilisateur_faible:soleil1" | chpasswd

echo "== Backing up configs BEFORE changing them =="
cp -n /etc/ssh/sshd_config /etc/ssh/sshd_config.bak || true
cp -n /etc/pam.d/common-auth /etc/pam.d/common-auth.bak || true

echo "== Enabling password authentication (needed for Scenario A) =="
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#\?UsePAM.*/UsePAM yes/' /etc/ssh/sshd_config
grep -q '^PasswordAuthentication' /etc/ssh/sshd_config || echo "PasswordAuthentication yes" >> /etc/ssh/sshd_config
# Drop-in guarantees the setting wins over any cloud-init default.
printf 'PasswordAuthentication yes\nUsePAM yes\n' > /etc/ssh/sshd_config.d/00-lab-password.conf

echo "== (Re)starting services =="
systemctl enable --now ssh || systemctl enable --now sshd
systemctl enable --now rsyslog || true
sshd -t && systemctl restart ssh || systemctl restart sshd

echo
echo "OK — unprotected server is up. Now:"
echo "  1. Install Tailscale:  curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up"
echo "  2. Note YOUR target IP:  tailscale ip -4"
echo "  3. Give that IP to P2, then take a VirtualBox snapshot: 'unprotected'"
echo "  4. Tell P2: Scenario A can start (hydra should find soleil1)."
