"""Optional localhost server for the dashboard (stdlib only).

Most users can just double-click dashboard.html (data is baked in). This is a
convenience for anyone who prefers http://localhost.

Usage:  python serve.py   then open http://localhost:8000/dashboard.html
"""
from __future__ import annotations

import http.server
import socketserver
from pathlib import Path

PORT = 8000
BASE_DIR = Path(__file__).resolve().parent


def main() -> None:
    handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(BASE_DIR), **k)
    with socketserver.TCPServer(("", PORT), handler) as httpd:
        print(f"Serving {BASE_DIR} at http://localhost:{PORT}/dashboard.html (Ctrl+C to stop)")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
