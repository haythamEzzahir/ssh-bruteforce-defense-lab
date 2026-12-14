#!/usr/bin/env python3
"""Send a single event to the backend (used by fail2ban action)."""
import json
import os
import sys
import urllib.request
from datetime import datetime


def main():
    if len(sys.argv) < 3:
        print("Usage: send_event.py <type> <ip> [username]")
        raise SystemExit(2)
    evt = {
        "type": sys.argv[1],
        "ip": sys.argv[2],
        "username": sys.argv[3] if len(sys.argv) > 3 else "",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "host": "target-server",
    }
    api_url = os.environ.get("API_URL", "http://BACKEND_IP:8000/events")
    api_key = os.environ.get("API_KEY", "change-me")
    req = urllib.request.Request(
        api_url,
        json.dumps(evt).encode(),
        {"Content-Type": "application/json", "X-API-Key": api_key},
    )
    try:
        urllib.request.urlopen(req, timeout=3)
    except Exception as e:
        print("send failed:", e)


if __name__ == "__main__":
    main()
