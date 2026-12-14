#!/usr/bin/env python3
"""Tail auth.log and forward failed/successful login events to the backend."""
import json
import os
import re
import time
import urllib.request
from datetime import datetime

API_URL = os.environ.get("API_URL", "http://BACKEND_IP:8000/events")
API_KEY = os.environ.get("API_KEY", "change-me")
LOG = os.environ.get("AUTH_LOG", "/var/log/auth.log")
FALLBACK = os.environ.get("SHIPPER_FALLBACK", "/var/log/shipper_fallback.log")

FAILED = re.compile(r"Failed password for (?:invalid user )?(\S+) from (\S+) port")
ACCEPT = re.compile(r"Accepted password for (\S+) from (\S+) port")
LOCKED = re.compile(
    r"pam_faillock.*(?:account|user) (\S+).*temporarily locked|"
    r"Consecutive login failures for user (\S+)"
)


def send(evt):
    evt["timestamp"] = datetime.now().isoformat(timespec="seconds")
    evt.setdefault("host", "target-server")
    req = urllib.request.Request(
        API_URL,
        json.dumps(evt).encode(),
        {"Content-Type": "application/json", "X-API-Key": API_KEY},
    )
    try:
        urllib.request.urlopen(req, timeout=3)
    except Exception:
        try:
            with open(FALLBACK, "a", encoding="utf-8") as f:
                f.write(json.dumps(evt) + "\n")
        except Exception:
            pass


def tail(path):
    while not os.path.exists(path):
        time.sleep(1)
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        f.seek(0, 2)
        while True:
            line = f.readline()
            if not line:
                time.sleep(0.3)
                continue
            yield line


def main():
    for line in tail(LOG):
        m = FAILED.search(line)
        if m:
            send({"type": "failed_login", "username": m.group(1), "ip": m.group(2)})
            continue
        m = ACCEPT.search(line)
        if m:
            send({"type": "successful_login", "username": m.group(1), "ip": m.group(2)})
            continue
        m = LOCKED.search(line)
        if m:
            user = m.group(1) or m.group(2) or ""
            send({"type": "lockout", "username": user, "ip": ""})


if __name__ == "__main__":
    main()
