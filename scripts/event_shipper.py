#!/usr/bin/env python3
"""Event shipper (P1): watch /var/log/auth.log live and POST every event.

Sends JSON events like:
  {"type": "failed_login", "ip": "100.64.0.12", "username": "utilisateur_faible",
   "timestamp": "2026-12-15T10:32:05", "host": "target-server"}

Config comes from environment variables (systemd EnvironmentFile):
  API_URL   e.g. http://BACKEND_IP:8000/events
  API_KEY   shared secret, sent as header X-API-Key

If the backend is unreachable, events are appended to a fallback log
file instead of being lost.
"""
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
HOST = "target-server"

FAILED = re.compile(r"Failed password for (?:invalid user )?(\S+) from (\S+) port")
ACCEPT = re.compile(r"Accepted password for (\S+) from (\S+) port")
LOCKED = re.compile(
    r"pam_faillock.*account temporarily locked.*user (\S+)|"
    r"pam_faillock.*Consecutive login failures for user (\S+)"
)


def send(evt):
    evt.setdefault("timestamp", datetime.now().isoformat(timespec="seconds"))
    evt.setdefault("host", HOST)
    req = urllib.request.Request(
        API_URL,
        json.dumps(evt).encode(),
        {"Content-Type": "application/json", "X-API-Key": API_KEY},
    )
    try:
        urllib.request.urlopen(req, timeout=3)
        print("sent:", evt, flush=True)
    except Exception as e:
        print("backend unreachable, keeping event locally:", e, flush=True)
        try:
            with open(FALLBACK, "a") as f:
                f.write(json.dumps(evt) + "\n")
        except OSError:
            try:
                with open("shipper_fallback.log", "a") as f:
                    f.write(json.dumps(evt) + "\n")
            except OSError:
                pass


def wait_for_file(path):
    while not os.path.exists(path):
        print(f"waiting for {path} ... (is rsyslog running?)", flush=True)
        time.sleep(2)


def main():
    wait_for_file(LOG)
    print(f"watching {LOG} -> {API_URL}", flush=True)
    with open(LOG, errors="ignore") as f:
        f.seek(0, 2)  # start at the end: only NEW events are sent
        inode = os.fstat(f.fileno()).st_ino
        while True:
            line = f.readline()
            if not line:
                # Handle log rotation/truncation (e.g. logrotate toasts the file).
                try:
                    st = os.stat(LOG)
                    if st.st_ino != inode or st.st_size < f.tell():
                        f.seek(0)
                        inode = st.st_ino
                except OSError:
                    pass
                time.sleep(0.3)
                continue
            if m := FAILED.search(line):
                send({"type": "failed_login", "username": m[1], "ip": m[2]})
            elif m := ACCEPT.search(line):
                send({"type": "successful_login", "username": m[1], "ip": m[2]})
            elif m := LOCKED.search(line):
                send({"type": "lockout", "username": m[1] or m[2], "ip": ""})


if __name__ == "__main__":
    main()
