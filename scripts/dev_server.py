#!/usr/bin/env python3
"""
Dev webserver: serves static files and opens the default browser.
Usage: python scripts/dev_server.py [port] [directory]
  Default: port 8000, directory = systems/admin-dashboard
"""
import argparse
import http.server
import os
import socket
import sys
import threading
import time
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(ROOT, "systems", "admin-dashboard")
DEFAULT_PORT = 8000


def find_free_port(start: int) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return s.getsockname()[1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Dev server: serve static files and open browser.")
    parser.add_argument("port", nargs="?", type=int, default=DEFAULT_PORT, help="Port (default: 8000)")
    parser.add_argument("directory", nargs="?", default=DEFAULT_DIR, help="Directory to serve")
    parser.add_argument("--no-open", action="store_true", help="Do not open browser")
    args = parser.parse_args()

    directory = os.path.abspath(args.directory)
    if not os.path.isdir(directory):
        print(f"Not a directory: {directory}", file=sys.stderr)
        sys.exit(1)

    port = args.port or find_free_port(DEFAULT_PORT)
    url = f"http://127.0.0.1:{port}"

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=directory, **k)

        def log_message(self, format, *args):  # noqa: A003
            print(f"[{self.log_date_time_string()}] {format % args}")

    server = http.server.HTTPServer(("", port), Handler)

    def open_browser() -> None:
        time.sleep(0.8)
        webbrowser.open(url)

    if not args.no_open:
        threading.Thread(target=open_browser, daemon=True).start()

    print(f"Serving {directory} at {url}")
    if not args.no_open:
        print("Opening browser...")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        server.shutdown()


if __name__ == "__main__":
    main()
