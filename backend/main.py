"""Brute-force lab backend (P3).

Receives events from the target server (P1), stores them in SQLite, analyzes
them, alerts on bans, and serves the stats the dashboard (P2) reads.
The contract with P1 and P2 is documented in docs/API.md.
"""
import os
import secrets
import smtplib
import sqlite3
import threading
from contextlib import closing
from datetime import datetime
from email.mime.text import MIMEText
from typing import Literal, Optional, get_args

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

# Shared secret: must match API_KEY in P1's event-shipper.service and notify_backend.conf.
# Set it in the environment, never in this file.
API_KEY = os.environ.get("API_KEY", "change-me")
DB = os.environ.get("EVENTS_DB", os.environ.get("DB_PATH", "events.db"))
# An IP is "suspicious" from this many failed logins, or this many usernames tried.
SUSPICIOUS_FAILS = int(os.environ.get("SUSPICIOUS_FAILS", "5"))
SUSPICIOUS_USERS = int(os.environ.get("SUSPICIOUS_USERS", "3"))

EventType = Literal["failed_login", "successful_login", "ban", "unban", "lockout"]

app = FastAPI(title="Brute-force lab backend")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # fine for a lab demo
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- storage -----------------------------------------------------------------


def query(sql, params=()):
    with closing(sqlite3.connect(DB, timeout=10)) as con:
        return con.execute(sql, params).fetchall()


def execute(sql, params=()):
    """Run one write and commit it. Returns the number of rows changed."""
    with closing(sqlite3.connect(DB, timeout=10)) as con:
        with con:
            return con.execute(sql, params).rowcount


def init_db():
    with closing(sqlite3.connect(DB)) as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT,
                ip TEXT,
                username TEXT,
                timestamp TEXT,
                host TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_events_type_ip ON events (type, ip);
            -- one row per alert already sent, so threshold alerts fire once per IP
            CREATE TABLE IF NOT EXISTS alerts (
                ip TEXT,
                kind TEXT,
                timestamp TEXT,
                PRIMARY KEY (ip, kind)
            );
            """
        )


init_db()


# --- POST /events (from P1) --------------------------------------------------


class Event(BaseModel):
    """The event format agreed with P1 (see docs/API.md)."""

    type: EventType
    ip: Optional[str] = ""
    username: Optional[str] = ""
    timestamp: Optional[str] = Field(default=None, validate_default=True)
    host: Optional[str] = ""

    @field_validator("ip", "username", "host")
    @classmethod
    def none_to_empty(cls, value):
        return value or ""

    @field_validator("timestamp")
    @classmethod
    def iso_or_now(cls, value):
        if value is None:
            return datetime.now().isoformat(timespec="seconds")
        datetime.fromisoformat(value)  # raises ValueError -> 422
        return value


def require_api_key(x_api_key: str = Header(None)):
    if x_api_key is None or not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="bad api key")


@app.post("/events", dependencies=[Depends(require_api_key)])
def receive_event(event: Event):
    execute(
        "INSERT INTO events (type, ip, username, timestamp, host) VALUES (?, ?, ?, ?, ?)",
        (event.type, event.ip, event.username, event.timestamp, event.host),
    )
    if event.type == "ban":
        send_ban_alert(event)
    elif event.type == "failed_login" and event.ip:
        check_threshold(event)
    return {"ok": True}


# --- GET endpoints read by P2's dashboard -------------------------------------


@app.get("/stats/top-ips")
def top_ips():
    rows = query(
        """
        SELECT ip, COUNT(*) AS count FROM events
        WHERE type = 'failed_login' AND ip != ''
        GROUP BY ip ORDER BY count DESC LIMIT 10
        """
    )
    return [{"ip": r[0], "count": r[1]} for r in rows]


@app.get("/stats/attempts-over-time")
def attempts_over_time():
    rows = query(
        """
        SELECT substr(timestamp, 1, 16) AS minute, COUNT(*) FROM events
        WHERE type = 'failed_login'
        GROUP BY minute ORDER BY minute
        """
    )
    return [{"time": r[0], "count": r[1]} for r in rows]


@app.get("/stats/banned")
def banned():
    # An IP is banned if its latest ban/unban event (by arrival order, not by
    # timestamp: a fail2ban restart can unban and re-ban in the same second) is a ban.
    rows = query(
        """
        SELECT e.ip, e.timestamp FROM events e
        JOIN (SELECT ip, MAX(id) AS last_id FROM events
              WHERE type IN ('ban', 'unban') GROUP BY ip) last
          ON e.id = last.last_id
        WHERE e.type = 'ban'
        ORDER BY e.id
        """
    )
    return [{"ip": r[0], "since": r[1]} for r in rows]


@app.get("/events/recent")
def recent():
    rows = query(
        "SELECT timestamp, type, ip, username FROM events ORDER BY id DESC LIMIT 30"
    )
    return [
        {"timestamp": r[0], "type": r[1], "ip": r[2], "username": r[3]} for r in rows
    ]


# --- analysis -----------------------------------------------------------------


def ip_history(ip):
    """Failed-login count and the sorted usernames an IP tried."""
    count = query(
        "SELECT COUNT(*) FROM events WHERE type = 'failed_login' AND ip = ?", (ip,)
    )[0][0]
    users = [r[0] for r in query(
        "SELECT DISTINCT username FROM events "
        "WHERE type = 'failed_login' AND ip = ? AND username != '' ORDER BY username",
        (ip,),
    )]
    return count, users


def suspicion_reasons(failed, usernames):
    reasons = []
    if failed >= SUSPICIOUS_FAILS:
        reasons.append("many_failures")
    if len(usernames) >= SUSPICIOUS_USERS:
        reasons.append("many_usernames")
    return reasons


@app.get("/stats/suspicious")
def suspicious():
    banned_ips = {b["ip"] for b in banned()}
    rows = query(
        """
        SELECT ip, MIN(timestamp), MAX(timestamp) FROM events
        WHERE type = 'failed_login' AND ip != ''
        GROUP BY ip ORDER BY COUNT(*) DESC, ip
        """
    )
    flagged = []
    for ip, first_seen, last_seen in rows:
        failed, users = ip_history(ip)
        reasons = suspicion_reasons(failed, users)
        if reasons:
            flagged.append({
                "ip": ip,
                "failed": failed,
                "usernames": users,
                "first_seen": first_seen,
                "last_seen": last_seen,
                "banned": ip in banned_ips,
                "reasons": reasons,
            })
    return flagged


@app.get("/stats/summary")
def summary():
    """Totals for the before/after results table (one DB per scenario)."""
    counts = dict(query("SELECT type, COUNT(*) FROM events GROUP BY type"))
    first, last, ips = query(
        """
        SELECT MIN(timestamp), MAX(timestamp), COUNT(DISTINCT NULLIF(ip, ''))
        FROM events WHERE type = 'failed_login'
        """
    )[0]
    seconds = None
    if first:
        delta = datetime.fromisoformat(last) - datetime.fromisoformat(first)
        seconds = int(delta.total_seconds())
    return {
        **{t: counts.get(t, 0) for t in get_args(EventType)},
        "attacker_ips": ips,
        "active_bans": len(banned()),
        "first_failed": first,
        "last_failed": last,
        "attack_seconds": seconds,
    }


# --- alerts -------------------------------------------------------------------


def send_ban_alert(event):
    failed, users = ip_history(event.ip)
    body = (
        f"IP {event.ip} was banned on {event.host or 'the target'} "
        f"at {event.timestamp}.\n\n"
        f"Failed logins from this IP: {failed}\n"
        f"Usernames tried: {', '.join(users) or '-'}\n"
    )
    notify(f"Brute-force alert: IP {event.ip} banned", body)


def check_threshold(event):
    """Alert once when an IP first becomes suspicious (it may not be banned yet)."""
    failed, users = ip_history(event.ip)
    reasons = suspicion_reasons(failed, users)
    if not reasons:
        return
    first_time = execute(
        "INSERT OR IGNORE INTO alerts (ip, kind, timestamp) VALUES (?, 'suspicious', ?)",
        (event.ip, event.timestamp),
    )
    if first_time:
        body = (
            f"IP {event.ip} looks like a brute-force attacker "
            f"({', '.join(reasons)}), as of {event.timestamp}.\n\n"
            f"Failed logins from this IP: {failed}\n"
            f"Usernames tried: {', '.join(users) or '-'}\n"
        )
        notify(f"Brute-force alert: suspicious IP {event.ip}", body)


def notify(subject, body):
    """Email the team (Gmail app password from env), else print to the console.

    Sending runs in a background thread: P1's scripts give up after 3 s, and an
    SMTP login can take longer than that.
    """
    sender = os.environ.get("ALERT_EMAIL_FROM", "")
    to = os.environ.get("ALERT_EMAIL_TO", sender)
    password = os.environ.get("ALERT_EMAIL_PASSWORD", "")
    if not (sender and to and password):
        print(f"[alert] {subject} (email not configured)\n{body}", flush=True)
        return
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to
    threading.Thread(target=_smtp_send, args=(msg, sender, password), daemon=True).start()


def _smtp_send(msg, sender, password):
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as s:
            s.login(sender, password)
            s.send_message(msg)
        print(f"[alert] email sent: {msg['Subject']}", flush=True)
    except Exception as e:
        print(f"[alert] email failed: {e}", flush=True)
