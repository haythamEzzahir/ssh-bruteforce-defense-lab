#!/usr/bin/env python3
"""Ban notifier (P1): called by fail2ban on every ban / unban.

Usage (set by fail2ban in notify_backend.conf):
  python3 send_event.py ban <ip>
  python3 send_event.py unban <ip>

Reads API_URL / API_KEY from the environment, or from
/opt/bruteforce/backend.env (fail2ban does not inherit the shipper's
systemd environment, so it must read the file itself).
"""
import json
import os
import sys
import urllib.request
from datetime import datetime

HOST = "target-server"
ENV_FILE = "/opt/bruteforce/backend.env"
FALLBACK = "/var/log/shipper_fallback.log"


def load_env_file(path):
    """Tiny KEY=VALUE reader — enough for our backend.env, no dotenv needed."""
    env = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip()
    except OSError:
        pass
    return env


def main():
    if len(sys.argv) < 3:
        sys.exit("Usage: send_event.py <ban|unban|...> <ip> [username]")
    from_file = load_env_file(ENV_FILE)
    api_url = os.environ.get("API_URL") or from_file.get(
        "API_URL", "http://BACKEND_IP:8000/events"
    )
    api_key = os.environ.get("API_KEY") or from_file.get("API_KEY", "change-me")

    evt = {
        "type": sys.argv[1],
        "ip": sys.argv[2],
        "username": sys.argv[3] if len(sys.argv) > 3 else "",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "host": HOST,
    }
    req = urllib.request.Request(
        api_url,
        json.dumps(evt).encode(),
        {"Content-Type": "application/json", "X-API-Key": api_key},
    )
    try:
        urllib.request.urlopen(req, timeout=3)
        print("sent:", evt)
    except Exception as e:
        # Never break fail2ban for a backend problem: keep the event, exit 0.
        print(f"backend unreachable ({e}), event kept locally", file=sys.stderr)
        try:
            with open(FALLBACK, "a") as f:
                f.write(json.dumps(evt) + "\n")
        except OSError:
            pass


if __name__ == "__main__":
    main()
