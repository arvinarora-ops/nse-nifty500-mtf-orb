#!/usr/bin/env python3
"""
Local live auto-updating server for the Nifty 500 MTF + 15m ORB Dashboard.
Zero external dependencies (Python 3 stdlib only).

Usage:
    python3 server.py
    PORT=9000 python3 server.py
"""

import http.server
import json
import os
import subprocess
import sys
import threading
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "mtf_orb_data.json")
INDEX_FILE = os.path.join(BASE_DIR, "index.html")
SYNC_LOCK = threading.Lock()
SYNCING = False


def run_sync():
    global SYNCING
    with SYNC_LOCK:
        if SYNCING:
            return False
        SYNCING = True
    try:
        subprocess.run(
            [sys.executable, os.path.join(BASE_DIR, "fetch_mtf_orb_data.py"), DATA_FILE],
            cwd=BASE_DIR,
            check=True,
        )
        subprocess.run(
            [sys.executable, os.path.join(BASE_DIR, "build_dashboard.py"), INDEX_FILE],
            cwd=BASE_DIR,
            check=True,
        )
        return True
    finally:
        with SYNC_LOCK:
            SYNCING = False


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_GET(self):
        if self.path.startswith("/api/data"):
            if os.path.exists(DATA_FILE):
                with open(DATA_FILE, "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()
            return

        if self.path.startswith("/api/sync"):
            ok = run_sync()
            if os.path.exists(DATA_FILE):
                with open(DATA_FILE, "rb") as f:
                    body = f.read()
                self.send_response(200 if ok else 202)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(500)
                self.end_headers()
            return

        super().do_GET()


def main():
    port = int(os.environ.get("PORT", "8766"))
    server = http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"NSE Nifty 500 MTF + 15m ORB Server running on http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")


if __name__ == "__main__":
    main()
