#!/usr/bin/env python3
"""Mock backend (P1): fake P3 backend, ONLY to test your shipper early.

Run it anywhere (your laptop or the target VM):
    python3 scripts/mock_backend.py

Every POST /events is printed to the console and kept in memory.
Open http://localhost:8000/events/recent in a browser to see what arrived.
Replace this with P3's real FastAPI backend as soon as it is ready.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

events = []


class H(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode() if length else ""
        print("X-API-Key:", self.headers.get("X-API-Key"), flush=True)
        print("body:", raw, flush=True)
        try:
            events.append(json.loads(raw))
        except ValueError:
            events.append({"raw": raw})
        self._json(200, {"ok": True, "received": len(events)})

    def do_GET(self):
        if self.path == "/events/recent":
            self._json(200, list(reversed(events[-30:])))
        elif self.path == "/stats/top-ips":
            from collections import Counter

            counts = Counter(
                e.get("ip", "") for e in events if e.get("type") == "failed_login"
            )
            self._json(200, [{"ip": ip, "count": n} for ip, n in counts.most_common(10)])
        else:
            self._json(200, {"ok": True, "mock": True, "received": len(events)})

    def log_message(self, *args):  # keep the console clean, we print ourselves
        pass


if __name__ == "__main__":
    print("mock backend on http://0.0.0.0:8000  (POST /events)", flush=True)
    HTTPServer(("0.0.0.0", 8000), H).serve_forever()
