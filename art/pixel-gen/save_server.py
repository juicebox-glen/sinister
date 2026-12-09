#!/usr/bin/env python3
"""
Tiny local server the pixel editor's SAVE button talks to. The static file
server (port 8765) can't handle POST requests, so this is a second, small
process: it exposes POST /save-skull, which pushes the submitted grid into
every page in pages-data.js via sync_skull.sync_skull(), and nothing else.

Run it alongside the static server while using pixel-editor.html:
    python3 art/pixel-gen/save_server.py
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sync_skull import sync_skull  # noqa: E402

PORT = 8766


class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_POST(self):
        if self.path != "/save-skull":
            self.send_response(404)
            self._cors()
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        try:
            payload = json.loads(body)
            rows = payload["rows"]
            result = sync_skull(rows)
        except Exception as e:
            result = {"ok": False, "error": f"server error: {e}"}
        code = 200 if result.get("ok") else 400
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode("utf-8"))

    def log_message(self, fmt, *args):
        print("[save_server]", fmt % args)


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"save_server listening on http://127.0.0.1:{PORT}  (POST /save-skull)")
    srv.serve_forever()
