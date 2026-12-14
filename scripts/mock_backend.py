#!/usr/bin/env python3
"""Mock backend receiver for local testing (P1). Prints received events."""
from http.server import BaseHTTPRequestHandler, HTTPServer


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        print(self.headers.get("X-API-Key"), body.decode(), flush=True)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print("Mock backend listening on http://0.0.0.0:8000/events")
    HTTPServer(("0.0.0.0", 8000), H).serve_forever()
