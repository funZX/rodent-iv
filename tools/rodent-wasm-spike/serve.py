#!/usr/bin/env python3
import argparse
import socket
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

MAX_TELEMETRY_BODY_BYTES = 4096
MAX_STARTUP_LOG_BYTES = 64 * 1024
REQUEST_READ_TIMEOUT_SECONDS = 2


def create_handler(directory: Path, startup_log: Path):
    log_lock = Lock()

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)

        def do_POST(self):
            if self.path != "/__spike_log":
                self.send_error(404)
                return

            try:
                body_size = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self.send_error(400)
                return
            if not 0 < body_size <= MAX_TELEMETRY_BODY_BYTES:
                self.send_error(400)
                return

            self.connection.settimeout(REQUEST_READ_TIMEOUT_SECONDS)
            try:
                body = self.rfile.read(body_size)
            except socket.timeout:
                self.send_error(408)
                return
            if len(body) != body_size:
                self.send_error(400)
                return

            entry = body.decode("utf-8", "replace") + "\n"
            with log_lock:
                current_size = startup_log.stat().st_size if startup_log.exists() else 0
                entry_size = len(entry.encode("utf-8"))
                if current_size + entry_size > MAX_STARTUP_LOG_BYTES:
                    self.send_error(413)
                    return
                with startup_log.open("a", encoding="utf-8") as log_file:
                    log_file.write(entry)
            self.send_response(204)
            self.end_headers()

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Serve the Rodent Worker harness and capture startup events.")
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--startup-log", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    args.startup_log.parent.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(
        ("127.0.0.1", args.port),
        create_handler(args.directory, args.startup_log),
    )
    server.daemon_threads = True
    server.serve_forever()


if __name__ == "__main__":
    main()
