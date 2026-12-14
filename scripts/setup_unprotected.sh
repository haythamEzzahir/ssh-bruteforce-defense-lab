#!/bin/bash
# Run on the Ubuntu TARGET server (Scenario A - unprotected).
set -euo pipefail

apt update
apt install -y openssh-server python3 curl rsyslog

id utilisateur_faible &>/dev/null || adduser --disabled-password --gecos "" utilisateur_faible
echo "utilisateur_faible:soleil1" | chpasswd

cp -n /etc/ssh/sshd_config /etc/ssh/sshd_config.bak || true
cp -n /etc/pam.d/common-auth /etc/pam.d/common-auth.bak || true
cp -n /etc/pam.d/common-account /etc/pam.d/common-account.bak || true

sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#\?UsePAM.*/UsePAM yes/' /etc/ssh/sshd_config

systemctl enable --now ssh
systemctl restart ssh
systemctl enable --now rsyslog || true

echo "Unprotected server ready. Test user: utilisateur_faible / soleil1"
echo "Take a VM snapshot named 'unprotected'."
