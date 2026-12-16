import os
import sqlite3
from datetime import datetime
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware

API_KEY = os.environ.get("API_KEY", "change-me")  # must match event_shipper.py and fail2ban notify action
DB = os.environ.get("DB_PATH", "events.db")

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def init_db():
    con = sqlite3.connect(DB)
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT,
            ip TEXT,
            username TEXT,
            timestamp TEXT,
            host TEXT
        )
        """
    )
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
        (
            event.get("type"),
            event.get("ip"),
            event.get("username"),
            event.get("timestamp", datetime.now().isoformat(timespec="seconds")),
            event.get("host"),
        ),
    )
    con.commit()
    con.close()
    if event.get("type") == "ban":
        send_email_alert(event)
    return {"ok": True}


@app.get("/stats/top-ips")
def top_ips():
    con = sqlite3.connect(DB)
    rows = con.execute(
        """
        SELECT ip, COUNT(*) as count FROM events
        WHERE type = 'failed_login' AND ip != ''
        GROUP BY ip ORDER BY count DESC LIMIT 10
        """
    ).fetchall()
    con.close()
    return [{"ip": r[0], "count": r[1]} for r in rows]


@app.get("/stats/attempts-over-time")
def attempts_over_time():
    con = sqlite3.connect(DB)
    rows = con.execute(
        """
        SELECT substr(timestamp, 1, 16) as minute, COUNT(*) FROM events
        WHERE type = 'failed_login'
        GROUP BY minute ORDER BY minute
        """
    ).fetchall()
    con.close()
    return [{"time": r[0], "count": r[1]} for r in rows]


@app.get("/stats/banned")
def banned():
    con = sqlite3.connect(DB)
    bans = con.execute(
        "SELECT ip, MAX(timestamp) FROM events WHERE type = 'ban' GROUP BY ip"
    ).fetchall()
    unbans = dict(
        con.execute(
            "SELECT ip, MAX(timestamp) FROM events WHERE type = 'unban' GROUP BY ip"
        ).fetchall()
    )
    con.close()
    return [
        {"ip": r[0], "since": r[1]}
        for r in bans
        if r[0] not in unbans or unbans[r[0]] < r[1]
    ]


@app.get("/events/recent")
def recent():
    con = sqlite3.connect(DB)
    rows = con.execute(
        "SELECT timestamp, type, ip, username FROM events ORDER BY id DESC LIMIT 30"
    ).fetchall()
    con.close()
    return [
        {"timestamp": r[0], "type": r[1], "ip": r[2], "username": r[3]} for r in rows
    ]


def send_email_alert(event):
    # Configure real credentials before demo (use an app password, never a real password).
    import os
    import smtplib
    from email.mime.text import MIMEText

    sender = os.environ.get("ALERT_EMAIL_FROM", "")
    to = os.environ.get("ALERT_EMAIL_TO", sender)
    password = os.environ.get("ALERT_EMAIL_PASSWORD", "")
    if not (sender and to and password):
        print(f"[alert] ban event (email not configured): {event}")
        return
    msg = MIMEText(f"IP {event.get('ip')} was banned at {event.get('timestamp')}")
    msg["Subject"] = "Brute-force alert: IP banned"
    msg["From"] = sender
    msg["To"] = to
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(sender, password)
            s.send_message(msg)
    except Exception as e:
        print("email failed:", e)
