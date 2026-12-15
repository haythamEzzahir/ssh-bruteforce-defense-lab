# Brute-Force Attack Detection and Blocking (SSH Defense Lab)

*Linux System Administration mini project (Project 8) | Team of 3*

We attacked our own SSH server, detected the attack, blocked it automatically, raised an alert, watched it live on a dashboard, and measured how much each protection helped.

> All attacks are run **only against our own lab machines**, never against any other system.

## 1. Context

SSH is one of the most attacked services on the Internet. Tools like hydra try thousands of passwords per minute against it. This project, part of the GICorps mission (TP4: _link to add_), compares three setups:

- **A: unprotected.** The attack runs freely.
- **B1: PAM lockout.** `pam_faillock` locks the *account* after 3 failures.
- **B2: PAM + fail2ban.** fail2ban also bans the attacker's *IP* after 3 failures.

## 2. Architecture

```mermaid
flowchart LR
    A["Attacker (Kali)<br/>hydra + wordlist"] -- "SSH password guesses" --> T["Target (Ubuntu)<br/>SSH + PAM faillock + fail2ban"]
    T -- "failed_login, lockout<br/>(event_shipper.py)" --> B["Backend (FastAPI + SQLite)<br/>storage, analysis"]
    T -- "ban, unban<br/>(fail2ban → send_event.py)" --> B
    B -- "email on ban /<br/>suspicious IP" --> M["Team mailbox"]
    B -- "JSON stats API" --> D["Dashboard (HTML/JS)"]
```

The machines talk over Tailscale. Every event carries the shared `X-API-Key`. The exact API is in [docs/API.md](docs/API.md).

| Role | Owns |
|---|---|
| **P1, Defender** | target server, PAM + fail2ban + SSH hardening, `event_shipper.py`, `send_event.py`, scenario logs |
| **P2, Attacker & dashboard** | hydra scenarios A/B1/B2, attack numbers and screenshots, `dashboard/` |
| **P3, Backend & docs** | `backend/` (FastAPI + SQLite, analysis, alerts), `scripts/analyse.sh`, this README, demo video |

## 3. How to reproduce

### Backend (P3's machine)

```bash
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
export API_KEY='<shared secret>'          # same value as P1's; never commit it
export EVENTS_DB=events_A.db              # one database per scenario: events_A.db, events_B.db
# optional email alerts (Gmail app password):
# export ALERT_EMAIL_FROM=... ALERT_EMAIL_PASSWORD=... ALERT_EMAIL_TO=...
.venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Check it from the target server: `curl http://<P3_TAILSCALE_IP>:8000/stats/summary`.

### Target server (P1, Ubuntu)

```bash
sudo bash scripts/setup_unprotected.sh                       # Scenario A
sudo API_URL=http://<P3_TAILSCALE_IP>:8000/events API_KEY='<shared secret>' \
     bash scripts/setup_protected.sh                         # Scenario B
```

Then install `event_shipper.py` as the `event-shipper` service (see `config/event-shipper.service`), with the same `API_URL` and `API_KEY`.

### Dashboard (P2)

```bash
python3 -m http.server 8080 -d dashboard
# open http://localhost:8080, set the API base to http://<P3_TAILSCALE_IP>:8000 (or "mock")
```

### Attack (P2, Kali)

```bash
time hydra -l utilisateur_faible -P wordlist.txt -t 4 ssh://<TARGET_IP>
```

### Report from the raw logs (works even without the backend)

```bash
./scripts/analyse.sh logs/auth_scenario_A.log > logs/report_A.txt
./scripts/analyse.sh logs/auth_scenario_B.log > logs/report_B.txt
```

The report gives total failed attempts, top IPs, usernames tried, successful logins, first/last attempt with the duration, and PAM lockouts. It also counts the `message repeated N times` lines that rsyslog writes when hydra reuses a connection.

### Tests

```bash
.venv/bin/pip install -r backend/requirements-dev.txt
.venv/bin/pytest
```

## 4. Results

_To fill from the real runs. Do not estimate: every cell comes from a source below._

| | A: unprotected | B1: PAM lockout | B2: PAM + fail2ban |
|---|---|---|---|
| Attempts before stop | 101 (password found) | | |
| Password found | yes (`soleil1`) | | |
| Attacker IP banned | no | | |
| Time to stop | 101.35s (real) | | |

| Row | Source |
|---|---|
| Attempts before stop | "Total failed attempts" in `logs/report_*.txt`, or `failed_login` in `GET /stats/summary` |
| Password found | P2's hydra output, and "Successful logins" in the report |
| Attacker IP banned | `logs/banned.txt` (`fail2ban-client status sshd`, from P1), or `GET /stats/banned` |
| Time to stop | P2's `time hydra`, and "Duration" in the report |

## 5. Conclusion: why both protections matter

- **PAM lockout (`pam_faillock`, `deny = 3`, `unlock_time = 120`) protects the account.** After 3 failures the account is locked, whatever IP the guesses come from, so it also slows down an attack spread over many IPs. But the attacker can keep connecting and trying other usernames. They can also lock the real user out on purpose (a denial of service).
- **fail2ban (`maxretry = 3`, `findtime = 60`, `bantime = 600`) protects the server.** After 3 failures in 60 s, the attacker's IP is dropped at the firewall for 10 minutes, for every username. It's cheap and stops a single attacker cold. But it can't see an attack spread over many IPs, and the attacker can wait for the ban to end.
- **Together** they cover each other's blind spots. fail2ban stops the loud single-source attack early, and PAM caps the guesses against any one account. The SSH hardening (`MaxAuthTries 3`, `PermitRootLogin no`, `LoginGraceTime 20`) shrinks the attack surface further.
- The **backend** adds visibility. Every attempt is recorded, suspicious IPs are flagged and an alert goes out even in Scenario A, where nothing blocks the attacker. Every ban produces an email.

## 6. Demo video

_Link to add._ Plan (2 to 3 minutes): problem (10 s) → Scenario A, hydra finds the password while the dashboard climbs (40 s) → protection configs (30 s) → Scenario B, lockout and ban, dashboard turns green, alert email (50 s) → results table and conclusion (20 s).

## Repository layout

- `backend/`: FastAPI app (`main.py`), requirements
- `dashboard/`: live dashboard (`app.js`, `events.sample.json` for mock mode)
- `scripts/`: target setup, event shipper, ban notifier, `analyse.sh`, mock backend
- `config/`: reference copies of faillock, jail.local, sshd hardening, fail2ban action, systemd unit
- `docs/`: [API contract](docs/API.md), P2's attack notes
- `logs/`: exported scenario logs and reports
- `tests/`: backend and `analyse.sh` tests
