# Role P3: Backend, Analysis, Docs and Demo

*Project 8: Brute-Force Attack Detection and Blocking | Linux System Administration | Team of 3*

**Your mission:** build the backend that receives and analyzes the events, write the documentation, and assemble the final demo.

---

## 1. What you deliver

| # | Deliverable | Used by |
|---|---|---|
| 1 | FastAPI backend: `POST /events` + stats endpoints | P2's dashboard |
| 2 | Event storage (SQLite) and analysis logic | the dashboard, the report |
| 3 | `analyse.sh` (log analysis from raw `auth.log`) | the before/after report |
| 4 | Email alert on ban | the demo |
| 5 | README, diagram, results table | everyone |
| 6 | Final video | everyone |

---

## 2. Step 0: Agree the contract with the team (first call)

Confirm with P1 and P2:

- **Event format (JSON):**

```json
{
  "type": "failed_login",
  "ip": "100.64.0.12",
  "username": "utilisateur_faible",
  "timestamp": "2026-12-15T10:32:05",
  "host": "target-server"
}
```

Allowed `type`: `failed_login`, `successful_login`, `ban`, `unban`, `lockout`.

- **API URL:** you will run the backend at `http://YOUR_TAILSCALE_IP:8000`
- **API key:** the shared secret, sent as header `X-API-Key`
- **Dashboard's expected endpoints** (agree exact shape with P2): `GET /stats/top-ips`, `GET /stats/attempts-over-time`, `GET /stats/banned`, `GET /events/recent`

Install Tailscale on your own machine too, so P1's shipper and P2's dashboard can both reach you:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

---

## 3. Step 1: Repo structure (yours)

```
backend/
  main.py
  requirements.txt
scripts/
  analyse.sh
dashboard/        (P2's file lives here too)
README.md
docs/
  diagram.png
```

---

## 4. Step 2: The FastAPI backend

`backend/requirements.txt`:

```
fastapi
uvicorn
```

`backend/main.py`:

```python
import sqlite3
from datetime import datetime
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware

API_KEY = "your-shared-secret"   # must match P1's event_shipper and fail2ban action
DB = "events.db"

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # fine for a lab demo
    allow_methods=["*"],
    allow_headers=["*"],
)

def init_db():
    con = sqlite3.connect(DB)
    con.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT, ip TEXT, username TEXT,
            timestamp TEXT, host TEXT
        )
    """)
    con.commit()
    con.close()

init_db()

@app.post("/events")
def receive_event(event: dict, x_api_key: str = Header(None)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="bad api key")
    con = sqlite3.connect(DB)
    con.execute(
        "INSERT INTO events (type, ip, username, timestamp, host) VALUES (?, ?, ?, ?, ?)",
        (event.get("type"), event.get("ip"), event.get("username"),
         event.get("timestamp", datetime.now().isoformat()), event.get("host"))
    )
    con.commit()
    con.close()

    if event.get("type") == "ban":
        send_email_alert(event)

    return {"ok": True}

@app.get("/stats/top-ips")
def top_ips():
    con = sqlite3.connect(DB)
    rows = con.execute("""
        SELECT ip, COUNT(*) as count FROM events
        WHERE type = 'failed_login' GROUP BY ip ORDER BY count DESC LIMIT 10
    """).fetchall()
    con.close()
    return [{"ip": r[0], "count": r[1]} for r in rows]

@app.get("/stats/attempts-over-time")
def attempts_over_time():
    con = sqlite3.connect(DB)
    rows = con.execute("""
        SELECT substr(timestamp, 1, 16) as minute, COUNT(*) FROM events
        WHERE type = 'failed_login' GROUP BY minute ORDER BY minute
    """).fetchall()
    con.close()
    return [{"time": r[0], "count": r[1]} for r in rows]

@app.get("/stats/banned")
def banned():
    con = sqlite3.connect(DB)
    bans = con.execute("""
        SELECT ip, MAX(timestamp) FROM events WHERE type = 'ban' GROUP BY ip
    """).fetchall()
    unbans = dict(con.execute(
        "SELECT ip, MAX(timestamp) FROM events WHERE type = 'unban' GROUP BY ip"
    ).fetchall())
    con.close()
    return [{"ip": r[0], "since": r[1]} for r in bans
            if r[0] not in unbans or unbans[r[0]] < r[1]]

@app.get("/events/recent")
def recent():
    con = sqlite3.connect(DB)
    rows = con.execute(
        "SELECT timestamp, type, ip, username FROM events ORDER BY id DESC LIMIT 30"
    ).fetchall()
    con.close()
    return [{"timestamp": r[0], "type": r[1], "ip": r[2], "username": r[3]} for r in rows]

def send_email_alert(event):
    import smtplib
    from email.mime.text import MIMEText
    msg = MIMEText(f"IP {event.get('ip')} was banned at {event.get('timestamp')}")
    msg["Subject"] = "Brute-force alert: IP banned"
    msg["From"] = "your-sender@gmail.com"
    msg["To"] = "your-sender@gmail.com"
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login("your-sender@gmail.com", "your-app-password")
            s.send_message(msg)
    except Exception as e:
        print("email failed:", e)
```

Run it:

```bash
pip install -r backend/requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

**Test immediately with a fake event**, before P1's shipper is ready:

```bash
curl -X POST http://localhost:8000/events \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-shared-secret" \
  -d '{"type":"failed_login","ip":"1.2.3.4","username":"test"}'
curl http://localhost:8000/stats/top-ips
```

**Email alert:** use a Gmail **app password** (not your real password), or skip email and just show the row appearing in `/stats/banned` live — it's optional and shouldn't block anything else.

---

## 5. Step 3: The analysis script (from raw logs, for the report)

`scripts/analyse.sh` — works directly on an exported `auth.log`, independent of the backend, so you can produce the before/after report even if the API has issues:

```bash
#!/bin/bash
# Usage: ./analyse.sh logs/auth_scenario_A.log
LOG="$1"

echo "== Total failed attempts =="
grep -c "Failed password" "$LOG"

echo
echo "== Top attacking IPs =="
grep "Failed password" "$LOG" | grep -oE "from [0-9.]+" | awk '{print $2}' | sort | uniq -c | sort -nr

echo
echo "== Targeted usernames =="
grep "Failed password" "$LOG" | grep -oE "for (invalid user )?[a-zA-Z_]+" | sed 's/for //; s/invalid user //' | sort | uniq -c | sort -nr

echo
echo "== First and last attempt =="
grep "Failed password" "$LOG" | head -1
grep "Failed password" "$LOG" | tail -1

echo
echo "== Account lockouts (pam_faillock) =="
grep -i "faillock" "$LOG" | grep -i "locked" || echo "none found"
```

```bash
chmod +x scripts/analyse.sh
./scripts/analyse.sh logs/auth_scenario_A.log > logs/report_A.txt
./scripts/analyse.sh logs/auth_scenario_B.log > logs/report_B.txt
```

For banned IPs, ask P1 for `logs/banned.txt` (the `fail2ban-client status sshd` output) and include it in the report.

---

## 6. Step 4: Results table and README

Collect from P1 (logs) and P2 (hydra numbers, screenshots):

| | A: unprotected | B1: PAM lockout | B2: PAM + fail2ban |
|---|---|---|---|
| Attempts before stop | | | |
| Password found | | | |
| Attacker IP banned | | | |
| Time to stop | | | |

**README sections:**

1. Context (GICorps mission, TP4 link, brute-force attacks on SSH)
2. Architecture diagram (attacker → target → backend → dashboard)
3. How to reproduce (`setup_unprotected.sh`, `setup_protected.sh`, backend, dashboard)
4. Results table
5. Conclusion: what PAM lockout vs. fail2ban each protect against, and why both matter
6. Link to the demo video

A simple diagram (even hand-drawn or in draw.io) showing:

```
Attacker (Kali) --- hydra ---> Target (Ubuntu, SSH + fail2ban + PAM)
                                        |
                              events (failed_login, ban)
                                        v
                                 Backend (FastAPI + SQLite)
                                 --- email alert on ban
                                        |
                                        v
                                   Dashboard (P2)
```

---

## 7. Step 5: The demo video

**Plan (2 to 3 minutes):**

1. Intro: the problem, 10 s
2. Scenario A: hydra finds the password, dashboard shows attempts climbing, 40 s
3. The protection: briefly show the config files, 30 s
4. Scenario B: hydra stopped, lockout and ban visible, dashboard badge turns green, 50 s
5. Before/after table and conclusion, 20 s

Record your own screen (backend logs, dashboard) while P1 and P2 record theirs, then edit the three together, or record one shared call.

---

## 8. Timeline (about 5 hours)

| Time | Task |
|---|---|
| 0:00 | Kickoff call: event format, API URL, key |
| 0:30 | Backend skeleton running, tested with `curl` |
| 1:30 | Stats endpoints finished, tested with fake data |
| 2:30 | Receiving real events from P1 during Scenario A |
| 3:00 | `analyse.sh` run on Scenario A log, report started |
| 3:30 | Email alert wired (optional), README skeleton filled |
| 4:15 | Receiving real events during Scenario B, `analyse.sh` on Scenario B log |
| 4:45 | Results table, README finished |
| 5:00 | Final call: video assembly |

---

## 9. Checklist: your role is done when

- [ ] `POST /events` stores events and rejects a bad API key
- [ ] `/stats/top-ips`, `/stats/banned`, `/events/recent` return real data from P1's scenarios
- [ ] An email (or at least a console message) fires on a `ban` event
- [ ] `analyse.sh` produces a clean report from both scenario logs
- [ ] The README has the results table, diagram, and a link to the video
- [ ] The video is recorded and under about 3 minutes

---

## 10. Common pitfalls

- **CORS errors in P2's dashboard:** make sure `CORSMiddleware` is enabled, as in the code above.
- **No events arriving:** check the API key matches exactly what P1 configured in `event_shipper.py` and the fail2ban action.
- **Email fails silently:** use an app password, not the account password, and test with a throwaway script before relying on it live.
- **Analysis report is empty:** verify `auth.log` actually contains `Failed password` lines (it needs `rsyslog` installed on Ubuntu).
- **Don't block on the email alert** — it's the easiest piece to cut if time runs out.

---

## 11. What you hand over

- **To P1:** the event format and the API address to send events to.
- **To P2:** the API endpoints and their exact response format.
- **To the whole team:** the README, diagram, results table, and the final video.
