#!/usr/bin/env python3
"""Import auth events from an auth.log file into the backend.

Supports both timestamp styles:
  - ISO 8601 (Ubuntu 24.04, e.g. "2026-12-17T14:50:05.464451+00:00")
  - classic syslog (e.g. "Dec 15 10:30:00")

Usage:
  python scripts/import_auth_log.py logs/auth_scenario_A.log http://localhost:8000/events change-me
"""
import json
import re
import sys
import urllib.request
from datetime import datetime

TS = r"(?:\d{4}-\d{2}-\d{2}T[0-9:.+\-]+|[A-Z][a-z]{2}\s+\d+\s[\d:]+)"
FAILED = re.compile(rf"^(?P<ts>{TS}).*Failed password for (?:invalid user )?(?P<user>\S+) from (?P<ip>\S+) port")
ACCEPT = re.compile(rf"^(?P<ts>{TS}).*Accepted password for (?P<user>\S+) from (?P<ip>\S+) port")
LOCKED = re.compile(
    rf"^(?P<ts>{TS}).*pam_faillock.*(?:Consecutive login failures for user (?P<user>\S+)"
    rf"|account temporarily locked.*user (?P<user2>\S+))"
)


def parse_ts(ts, year=None):
    if "T" in ts:  # already ISO 8601, keep the original date/time and offset
        return datetime.fromisoformat(ts).isoformat(timespec="seconds")
    year = year or datetime.now().year
    try:
        dt = datetime.strptime(f"{year} {ts}", "%Y %b %d %H:%M:%S")
        return dt.isoformat(timespec="seconds")
    except Exception:
        return datetime.now().isoformat(timespec="seconds")


def post(api_url, api_key, evt):
    req = urllib.request.Request(
        api_url,
        json.dumps(evt).encode(),
        {"Content-Type": "application/json", "X-API-Key": api_key},
    )
    urllib.request.urlopen(req, timeout=5).read()


def main():
    if len(sys.argv) < 4:
        print("Usage: import_auth_log.py <auth.log> <api_url> <api_key> [host]")
        raise SystemExit(2)
    path, api_url, api_key = sys.argv[1], sys.argv[2], sys.argv[3]
    host = sys.argv[4] if len(sys.argv) > 4 else "target-server"
    year = datetime.now().year
    sent = 0
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if m := FAILED.search(line):
                evt = {"type": "failed_login", "username": m.group("user"),
                       "ip": m.group("ip"), "timestamp": parse_ts(m.group("ts"), year), "host": host}
            elif m := ACCEPT.search(line):
                evt = {"type": "successful_login", "username": m.group("user"),
                       "ip": m.group("ip"), "timestamp": parse_ts(m.group("ts"), year), "host": host}
            elif m := LOCKED.search(line):
                evt = {"type": "lockout", "username": m.group("user") or m.group("user2") or "",
                       "ip": "", "timestamp": parse_ts(m.group("ts"), year), "host": host}
            else:
                continue
            post(api_url, api_key, evt)
            sent += 1
    print(f"Imported {sent} events")


if __name__ == "__main__":
    main()
