"""``bdx-checks --serve``: the report from a small local server that rechecks when you save a file.

The page polls ``/version``. Each poll compares the Day folder's files (and the Masterfile) by
modified time and size; when one changed, the checks run again (reading only what changed, see
``report.Cache``) and the page reloads where it was. ``/recheck`` reruns on demand.
Standard library only; it listens on 127.0.0.1 and stops with Ctrl-C.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from finance_tools.bdx_checks import report as R


class LiveReport:
    """The current report and what changed since the last check."""

    def __init__(self, account_current: Path, month: str, day: int | str, tolerance: float,
                 master: Path | None = None, out: Path | None = None):
        self.args = (account_current, month, day)
        self.tolerance, self.master, self.out = tolerance, master, out
        self.cache = R.Cache()
        self.lock = threading.Lock()
        self.version = 0
        self.signature: tuple = ()
        self.changed: list[str] = []
        self.report = None
        self.recheck(force=True)

    def recheck(self, force: bool = False) -> bool:
        """Reruns the checks when a file changed (or ``force``); True when it did."""
        with self.lock:
            signature = R.folder_signature(*self.args, self.master)
            if not force and signature == self.signature:
                return False
            before = {s[0]: s for s in self.signature}
            after = {s[0]: s for s in signature}
            self.changed = sorted(Path(p).name for p in set(before) | set(after) if before.get(p) != after.get(p)) \
                if self.signature else []
            self.report = R.run(*self.args, self.tolerance, self.master, cache=self.cache)
            self.signature = signature
            self.version += 1
            if self.out is not None:
                self.out.write_text(R.render_html(self.report), encoding="utf-8")
            if self.version > 1:
                print(f"{self.report.run_at:%H:%M:%S} rechecked ({', '.join(self.changed) or 'on request'})", flush=True)
            return True

    def html(self) -> str:
        return R.render_html(self.report, live=True, version=str(self.version), changed=self.changed[:6])


def handler(live: LiveReport):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: bytes, kind: str):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802 (http.server's name)
            path = self.path.split("?")[0]
            if path == "/":
                self._send(200, live.html().encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/version":
                live.recheck()
                self._send(200, json.dumps({"version": str(live.version)}).encode(), "application/json")
            elif path == "/recheck":
                live.recheck(force=True)
                self.send_response(303)
                self.send_header("Location", "/")
                self.end_headers()
            else:
                self._send(404, b"not found", "text/plain")

        def log_message(self, *args):  # quiet: the console shows the rechecks instead
            pass

    return Handler


def serve(live: LiveReport, port: int = 0) -> ThreadingHTTPServer:
    """A server on 127.0.0.1 (``port`` 0 = any free port); call ``serve_forever`` on it."""
    return ThreadingHTTPServer(("127.0.0.1", port), handler(live))
