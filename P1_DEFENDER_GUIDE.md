# P1 Defender — Beginner Guide (read this first)

## The whole project in 30 seconds

Imagine a door with a lock (SSH password). A hacker (P2) tries thousands of
passwords very fast. That is a **brute-force attack**.

- **P2 + Kali computer:** the attacker. He runs a program called Hydra that tries passwords from a list. The correct password `soleil1` is inside the list.
- **You (P1) + Ubuntu computer:** the target server. Your job is to (1) first be *unprotected*, so P2 succeeds and we can film it, (2) then become *protected*, so P2 fails.
- **P3 + his computer:** the backend. It receives messages from your server ("someone failed to log in", "this IP is now banned"), saves them, and can send an email alert.
- **P2's dashboard:** a web page that shows P3's messages live, so the jury can *see* the attack and the protection working.

The 3 computers talk to each other with **Tailscale**: a private virtual network. Every person installs Tailscale, logs into the **same Tailscale account/team**, and gets a private IP like `100.64.x.x`. With Tailscale, your computers can talk as if they were in the same room, even if you are in different cities.

## Your 2 special programs (the heart of your role)

1. **Event shipper** (`event_shipper.py`) — a small program always running on your server. It watches the file `/var/log/auth.log` line by line. When it sees `Failed password ...`, it immediately sends a small JSON message to P3's backend.
2. **Ban notifier** (`send_event.py`) — fail2ban calls it automatically when an IP is banned or unbanned. It sends a `ban` / `unban` message to the backend. *Your job is only to send the message — the email alert is P3's job.*

## Before you start — 3 things to agree with P2 and P3 (one call!)

1. **P3 tells you:** his backend IP (Tailscale) and the shared API key (a secret word). Example: backend at `http://100.64.x.x:8000/events`, key = the secret you both agree on.
2. **You tell P2:** your server's Tailscale IP. P1 source of truth for Hydra: `hydra -l utilisateur_faible -P wordlist.txt ssh://YOUR_IP`.
3. **Everyone:** same Tailscale team, same GitHub repo. P3 creates the repo if needed; you push only your files (`config/`, `scripts/`, `logs/`, this guide). **Never commit the API key.**

If P3's backend is not ready yet: no problem. Run `python3 scripts/mock_backend.py` on any machine and point your shipper at it — it prints everything it receives.

## Step-by-step on YOUR VirtualBox machine

> Rules: keep a **root/administrator terminal open** the whole time (so a mistake cannot lock you out of your own VM). Take VirtualBox **snapshots** at the two marked moments — snapshots are your "undo button".

### Step A — Unprotected server (Scenario A)

1. Create the Ubuntu VM in VirtualBox (Ubuntu Server 22.04 or 24.04, at least 1 GB RAM). Install normally, create your normal admin user.
2. Copy this repo into the VM (shared folder, `git clone`, USB — your choice).
3. Run: `sudo bash scripts/setup_unprotected.sh`
4. Install Tailscale (it needs *your* interaction, so it is not in the script):
   `curl -fsSL https://tailscale.com/install.sh | sh` then `sudo tailscale up` (**without** `--ssh`).
5. `tailscale ip -4` → that is YOUR IP. Send it to P2.
6. Test yourself: from another machine/terminal, `ssh utilisateur_faible@YOUR_IP` with a *wrong* password → should fail (normal). With `soleil1` → should succeed/login. That proves SSH works.
7. **VirtualBox snapshot: `unprotected`** ← take it now.
8. Call P2. He runs Hydra. You watch: `sudo tail -f /var/log/auth.log`.
   After his run: `sudo bash scripts/export_logs.sh A` → commits `logs/auth_scenario_A.log` + `logs/banned.txt` to GitHub for P3.

### Step B — Test the shipper alone (5 minutes, worth it)

1. Put the real values in the shipper (or the mock backend address for a solo test) — see `config/backend.env.example`. On the VM the file lives at `/opt/bruteforce/backend.env`; `setup_protected.sh` (Step C) creates it. For a quick manual test you can also run:
   `API_URL=http://BACKEND_IP:8000/events API_KEY=... python3 scripts/event_shipper.py`
2. In another terminal, try a *wrong* password: `ssh utilisateur_faible@localhost`.
3. Check the backend (or mock console): a `failed_login` event must appear with your IP and username `utilisateur_faible`. If yes → your shipper works. 🎉
   If nothing arrives: `sudo journalctl -u event-shipper` shows the shipper's own log (it prints every send and every error).

### Step C — Protected server (Scenario B)

1. Run: `sudo bash scripts/setup_protected.sh`
   (one command installs: PAM lockout → after 3 wrong passwords the *account* is locked for 2 minutes; fail2ban → after 3 failures the *IP* is banned for 10 minutes and your notifier warns the backend; SSH hardening; and the shipper service).
   If P3 has already given you his IP + key, you can pass them directly:
   `sudo API_URL=http://100.64.x.x:8000/events API_KEY=the-secret bash scripts/setup_protected.sh`
2. Test yourself: 3 wrong passwords on `utilisateur_faible`, then:
   - `sudo faillock --user utilisateur_faible` → the account is locked (even the correct password is refused now — that's correct!).
   - Reset: `sudo faillock --user utilisateur_faible --reset`
   - `sudo fail2ban-client status sshd` → after 3 failures from an IP, it must appear in "Banned IP list". Reset with `sudo fail2ban-client set sshd unbanip <IP>`.
3. **VirtualBox snapshot: `protected`** ← take it now.
4. Call P2 for Scenario B (first only the PAM lockout is visible, then with fail2ban too). Watch `sudo fail2ban-client status sshd` live. Afterward: `sudo bash scripts/export_logs.sh B` and push.

## Between every P2 run — reset (important!)

```bash
sudo fail2ban-client set sshd unbanip <P2_IP>                 # unban his IP
sudo faillock --user utilisateur_faible --reset               # unlock the account
```

## Screenshots YOU should take for P3/the report

1. `sudo fail2ban-client status sshd` showing the banned IP (Scenario B).
2. `sudo faillock --user utilisateur_faible` showing the locked account.
3. `tail -f /var/log/auth.log` during P2's Hydra run (failed passwords appearing).
4. The shipper log (`journalctl -u event-shipper`) showing `sent: {...failed_login...}` lines.

## If something goes wrong

| Symptom | Fix |
|---|---|
| Shipper sends nothing | Check the log path exists (`ls /var/log/auth.log`). Run `python3 scripts/event_shipper.py` manually to see errors. Read `journalctl -u event-shipper`. |
| No `auth.log` file | Your Ubuntu logs to journald only. `setup_unprotected.sh` installs `rsyslog`, which creates the file. Restart it: `sudo systemctl restart rsyslog`. |
| fail2ban does not ban | `sudo fail2ban-client status sshd` + read `/var/log/fail2ban.log`. Check `jail.local` really has a `[sshd]` section, then `sudo systemctl restart fail2ban`. |
| Backend unreachable | Use P3's **Tailscale IP**, never `localhost` (localhost = your own machine). From the VM: `ping <P3_IP>` first. |
| Locked out by PAM | Keep your admin/root terminal open; restore backups: `sudo cp /etc/pam.d/common-auth.bak /etc/pam.d/common-auth` and restart ssh. |
| P2 stays banned between runs | `unbanip` + `faillock --reset` (see above), or restore the `unprotected` snapshot. |
| Service name error | Ubuntu uses `ssh`; some distros use `sshd`. Check with `systemctl status ssh`. |

## Your deliverables — where each file lives in this repo

| Deliverable | File(s) |
|---|---|
| Config (faillock, jail, hardening, notify action, shipper service) | `config/` |
| Event shipper + ban notifier + mock backend | `scripts/event_shipper.py`, `scripts/send_event.py`, `scripts/mock_backend.py` |
| Rebuild-from-scratch scripts | `scripts/setup_unprotected.sh`, `scripts/setup_protected.sh` |
| Log exports for A and B | `logs/auth_scenario_A.log`, `logs/auth_scenario_B.log`, `logs/banned.txt` (via `scripts/export_logs.sh`) |
| This guide | `P1_DEFENDER_GUIDE.md` (P3 merges the useful parts into the final README) |

**Hand over:** to P2 → your Tailscale IP + "server ready, unprotected first, protected second". To P3 → the exported logs and a working event stream. To everyone → configs, scripts, screenshots.
