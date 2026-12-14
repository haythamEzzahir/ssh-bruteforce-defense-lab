# Role P1: Defender and Event Sender

*Project 8: Brute-Force Attack Detection and Blocking | Linux System Administration | Team of 3*

**Your mission:** build the target server, protect it, and make it **report everything that happens** (failed logins, bans) to the backend, so the dashboard has live data.

---

## 1. What you deliver

| # | Deliverable | Used by |
|---|---|---|
| 1 | Unprotected Ubuntu server (SSH + test user) | P2, for Scenario A |
| 2 | Protection: PAM lockout, fail2ban, SSH hardening | P2, for Scenario B |
| 3 | **Event shipper** (every failed login) + **ban notifier** (every ban) | Backend and dashboard |
| 4 | Log exports before and after protection | Everyone (README, analysis) |
| 5 | GitHub repo with `config/` and `scripts/` | Everyone |

---

## 2. Step 0: Agree the contract with the team (first call)

**Event format (JSON):**

```json
{
  "type": "failed_login",
  "ip": "100.64.0.12",
  "username": "utilisateur_faible",
  "timestamp": "2026-12-15T10:32:05",
  "host": "target-server"
}
```

Allowed `type` values: `failed_login`, `successful_login`, `ban`, `unban`, and optionally `lockout`.

Also agree on:

- **API URL:** `POST http://BACKEND_IP:8000/events`
- **Auth:** header `X-API-Key: <shared-secret>` (simple protection against fake events)
- **Test user and password:** `utilisateur_faible` / `soleil1`

**While the backend isn't ready, use this mock receiver** (`scripts/mock_backend.py`) so you can test your sending side right away:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        print(self.headers.get("X-API-Key"), body.decode(), flush=True)
        self.send_response(200)
        self.end_headers()

HTTPServer(("0.0.0.0", 8000), H).serve_forever()
```

---

## 3. Step 1: Repo and structure

```
config/        faillock.conf, jail.local, sshd_config changes, notify_backend.conf
scripts/       setup_unprotected.sh, setup_protected.sh, send_event.py,
               event_shipper.py, mock_backend.py
logs/          auth_scenario_A.log, auth_scenario_B.log, banned.txt
README.md
```

Push it early. Add secrets (the API key) to `.gitignore` and never commit them.

---

## 4. Step 2: Unprotected server (Scenario A)

`scripts/setup_unprotected.sh`:

```bash
#!/bin/bash
set -e
apt update && apt install -y openssh-server python3 curl
id utilisateur_faible &>/dev/null || adduser --disabled-password --gecos "" utilisateur_faible
echo "utilisateur_faible:soleil1" | chpasswd
cp -n /etc/ssh/sshd_config /etc/ssh/sshd_config.bak
cp -n /etc/pam.d/common-auth /etc/pam.d/common-auth.bak
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#\?UsePAM.*/UsePAM yes/' /etc/ssh/sshd_config
systemctl enable --now ssh && systemctl restart ssh
```

- Install Tailscale (`curl -fsSL https://tailscale.com/install.sh | sh`, then `sudo tailscale up`, **without** `--ssh`) so the attacker can reach you.
- If `/var/log/auth.log` doesn't exist: `sudo apt install rsyslog`.
- Take a **VM snapshot called "unprotected"**.

---

## 5. Step 3: The event shipper (the core of your role)

fail2ban only knows about bans, so you need a small program that **reads `auth.log` live and sends each failed login**.

`scripts/event_shipper.py`:

```python
#!/usr/bin/env python3
import json, os, re, time, urllib.request
from datetime import datetime

API_URL = os.environ.get("API_URL", "http://BACKEND_IP:8000/events")
API_KEY = os.environ.get("API_KEY", "change-me")
LOG = "/var/log/auth.log"

FAILED = re.compile(r"Failed password for (?:invalid user )?(\S+) from (\S+) port")
ACCEPT = re.compile(r"Accepted password for (\S+) from (\S+) port")
LOCKED = re.compile(r"pam_faillock.*account temporarily locked.*user (\S+)|"
                    r"pam_faillock.*Consecutive login failures for user (\S+)")

def send(evt):
    evt["timestamp"] = datetime.now().isoformat(timespec="seconds")
    evt["host"] = "target-server"
    req = urllib.request.Request(
        API_URL, json.dumps(evt).encode(),
        {"Content-Type": "application/json", "X-API-Key": API_KEY})
    try:
        urllib.request.urlopen(req, timeout=3)
    except Exception:
        with open("/var/log/shipper_fallback.log", "a") as f:
            f.write(json.dumps(evt) + "\n")   # keep the event if the backend is down

with open(LOG) as f:
    f.seek(0, 2)                       # start at the end of the file
    while True:
        line = f.readline()
        if not line:
            time.sleep(0.3)
            continue
        if m := FAILED.search(line):
            send({"type": "failed_login", "username": m[1], "ip": m[2]})
        elif m := ACCEPT.search(line):
            send({"type": "successful_login", "username": m[1], "ip": m[2]})
        elif m := LOCKED.search(line):
            send({"type": "lockout", "username": m[1] or m[2], "ip": ""})
```

Run it as a service so it starts on its own. `/etc/systemd/system/event-shipper.service`:

```ini
[Unit]
Description=Send auth events to the backend
After=network-online.target ssh.service

[Service]
Environment=API_URL=http://BACKEND_IP:8000/events
Environment=API_KEY=your-shared-secret
ExecStart=/usr/bin/python3 /opt/bruteforce/event_shipper.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo mkdir -p /opt/bruteforce && sudo cp scripts/*.py /opt/bruteforce/
sudo systemctl daemon-reload && sudo systemctl enable --now event-shipper
```

**Test:** run `ssh wrong@localhost` with a bad password and check that the event appears in the mock backend.

---

## 6. Step 4: Protection (Scenario B)

Do each layer, test it, then continue. **Keep a root session open the whole time**, and keep the `.bak` backups.

### 4.1 PAM account lockout (continues TP4, step 2.2)

`/etc/security/faillock.conf`:

```
deny = 3
unlock_time = 120
fail_interval = 900
```

In `/etc/pam.d/common-auth`, around the `pam_unix` line:

```
auth    required      pam_faillock.so preauth
auth    [success=1 default=ignore]  pam_unix.so nullok
auth    [default=die] pam_faillock.so authfail
auth    sufficient    pam_faillock.so authsucc
```

In `/etc/pam.d/common-account`:

```
account required pam_faillock.so
```

**Test:** 4 wrong passwords with `su - utilisateur_faible`, then `sudo faillock --user utilisateur_faible`.
**Reset:** `sudo faillock --user utilisateur_faible --reset`.

> `pam_tally2` is removed from recent distributions. Use `pam_faillock` (the TP allows it).

### 4.2 fail2ban and ban notification

```bash
sudo apt install -y fail2ban
```

`/opt/bruteforce/send_event.py` (called by fail2ban):

```python
#!/usr/bin/env python3
import json, os, sys, urllib.request
from datetime import datetime

evt = {"type": sys.argv[1], "ip": sys.argv[2], "username": "",
       "timestamp": datetime.now().isoformat(timespec="seconds"),
       "host": "target-server"}
req = urllib.request.Request(
    os.environ.get("API_URL", "http://BACKEND_IP:8000/events"),
    json.dumps(evt).encode(),
    {"Content-Type": "application/json",
     "X-API-Key": os.environ.get("API_KEY", "change-me")})
try:
    urllib.request.urlopen(req, timeout=3)
except Exception:
    pass
```

`/etc/fail2ban/action.d/notify_backend.conf`:

```ini
[Definition]
actionstart =
actionstop  =
actioncheck =
actionban   = /usr/bin/python3 /opt/bruteforce/send_event.py ban <ip>
actionunban = /usr/bin/python3 /opt/bruteforce/send_event.py unban <ip>
```

`/etc/fail2ban/jail.local`:

```ini
[sshd]
enabled  = true
maxretry = 3
findtime = 60
bantime  = 600
ignoreip = 127.0.0.1/8
action   = %(action_)s
           notify_backend
```

```bash
sudo systemctl restart fail2ban
sudo fail2ban-client status sshd
```

- Do **not** put the attacker's IP in `ignoreip`, or it will never be banned.
- The ban **email** is the backend's job. You only send the `ban` event.
- If fail2ban doesn't read `auth.log`, add `backend = systemd` in the jail.

### 4.3 SSH hardening (`/etc/ssh/sshd_config`)

```
MaxAuthTries 3
LoginGraceTime 20
PermitRootLogin no
```

```bash
sudo sshd -t && sudo systemctl restart ssh
```

Put all of section 4 in `scripts/setup_protected.sh` so the server can be rebuilt from scratch, then take the **VM snapshot "protected"**.

---

## 7. Step 5: Support the attack runs (live, with P2)

For each scenario:

1. Note the start (or clear the logs), then tell P2 to start the attack.
2. Watch `sudo tail -f /var/log/auth.log` and `sudo fail2ban-client status sshd`.
3. After the run, export the evidence:

```bash
sudo cp /var/log/auth.log logs/auth_scenario_A.log      # then _B after protection
sudo fail2ban-client status sshd > logs/banned.txt
sudo iptables -L f2b-sshd -n >> logs/banned.txt
```

4. Reset between runs:

```bash
sudo fail2ban-client set sshd unbanip IP_ATTAQUANT
sudo faillock --user utilisateur_faible --reset
```

---

## 8. Timeline (about 5 hours)

| Time | Task |
|---|---|
| 0:00 | Kickoff call: event format, API URL, key, repo |
| 0:30 | Repo, `setup_unprotected.sh`, Tailscale, snapshot |
| 1:30 | `event_shipper.py` and its service, tested with the mock backend |
| 2:30 | Scenario A live with P2 (real events flow to the backend) |
| 3:15 | PAM lockout, fail2ban, notify action, hardening, snapshot |
| 4:15 | Scenario B live with P2, export logs |
| 5:00 | Final call: README review, demo rehearsal |

---

## 9. Checklist: your role is done when

- [ ] The unprotected server lets hydra find the password
- [ ] Every failed login appears in the backend as `failed_login`
- [ ] After protection, the IP is banned after 3 attempts and a `ban` event arrives
- [ ] The account locks after 3 failures (visible with `faillock`)
- [ ] `setup_unprotected.sh` and `setup_protected.sh` rebuild the server from scratch
- [ ] Logs for Scenario A and B are in the repo

---

## 10. Common pitfalls

- **The shipper sends nothing:** check the log path, run `python3 event_shipper.py` manually, read `journalctl -u event-shipper`.
- **fail2ban doesn't ban:** read `/var/log/fail2ban.log` and check that `jail.local` has the `[sshd]` section.
- **Backend unreachable:** use the Tailscale IP of the backend machine, not `localhost`.
- **Locked out by PAM:** keep a root session open and restore the `.bak` files.
- **Failed logins stop after 3:** that is correct. It is exactly what the dashboard should show after the ban.
- **Never commit the API key.**

---

## 11. What you hand over

- **To P2 (attacker and dashboard):** a server ready to be attacked, unprotected first and protected second, plus the target's Tailscale IP.
- **To the backend developer:** a stream of events in the agreed format, sent with the shared API key.
- **To the whole team:** the setup scripts, the config files and the exported logs.
