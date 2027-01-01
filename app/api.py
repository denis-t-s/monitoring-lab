"""A tiny web service that you can break on purpose.

It is the "system under monitoring" in this lab. Besides answering requests it
publishes its own metrics on /metrics, the way a real service would.

Routes:
    GET  /                 the "business" request
    GET  /health           200 when healthy, 503 while the `unhealthy` fault is on
    GET  /metrics          Prometheus metrics
    GET  /fault            which faults are switched on
    POST /fault/errors     every second request to / fails with HTTP 500
    POST /fault/latency    requests to / take 0.8 s longer
    POST /fault/unhealthy  /health answers 503
    POST /fault/reset      switch every fault off
"""

from __future__ import annotations

import itertools
import json
import logging
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

FAULTS = ("errors", "latency", "unhealthy")
EXTRA_LATENCY_SECONDS = 0.8

REQUESTS = Counter("app_http_requests_total", "HTTP requests handled", ["route", "status"])
DURATION = Histogram(
    "app_http_request_duration_seconds",
    "Time spent handling a request",
    ["route"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
FAULT_ACTIVE = Gauge("app_fault_active", "1 while a fault is switched on", ["fault"])

# Create the series up front so they exist with the value 0. Without this the
# "errors / requests" query has no numerator until the first error happens,
# and "no data" is easy to mistake for "all good".
for _status in ("200", "500"):
    REQUESTS.labels(route="/", status=_status)
DURATION.labels(route="/")
for _fault in FAULTS:
    FAULT_ACTIVE.labels(fault=_fault).set(0)


class State:
    """Which faults are on. Shared by all request threads, hence the lock."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active: set[str] = set()
        self._counter = itertools.count(1)

    def set(self, fault: str) -> None:
        with self._lock:
            self._active.add(fault)
        FAULT_ACTIVE.labels(fault=fault).set(1)

    def reset(self) -> None:
        with self._lock:
            self._active.clear()
        for fault in FAULTS:
            FAULT_ACTIVE.labels(fault=fault).set(0)

    def active(self) -> list[str]:
        with self._lock:
            return sorted(self._active)

    def is_on(self, fault: str) -> bool:
        with self._lock:
            return fault in self._active

    def next_request_fails(self) -> bool:
        """With the `errors` fault on, every second request fails (50 %)."""
        with self._lock:
            return "errors" in self._active and next(self._counter) % 2 == 0


class Handler(BaseHTTPRequestHandler):
    state: State  # set by make_server()

    def do_GET(self) -> None:  # name required by BaseHTTPRequestHandler
        if self.path == "/":
            self._handle_business_request()
        elif self.path == "/health":
            if self.state.is_on("unhealthy"):
                self._reply(503, {"status": "unhealthy"})
            else:
                self._reply(200, {"status": "ok"})
        elif self.path == "/metrics":
            self._send(200, generate_latest(), CONTENT_TYPE_LATEST)
        elif self.path == "/fault":
            self._reply(200, {"active": self.state.active()})
        else:
            self._reply(404, {"error": "not found"})

    def do_POST(self) -> None:
        action = self.path.removeprefix("/fault/") if self.path.startswith("/fault/") else ""
        if action == "reset":
            self.state.reset()
        elif action in FAULTS:
            self.state.set(action)
        else:
            self._reply(404, {"error": "not found"})
            return
        logging.warning("fault change: %s -> active: %s", action, self.state.active() or "none")
        self._reply(200, {"active": self.state.active()})

    def _handle_business_request(self) -> None:
        started = time.perf_counter()
        if self.state.is_on("latency"):
            time.sleep(EXTRA_LATENCY_SECONDS)
        status = 500 if self.state.next_request_fails() else 200
        # Record before replying, so the metrics are up to date when the client gets the answer.
        REQUESTS.labels(route="/", status=str(status)).inc()
        DURATION.labels(route="/").observe(time.perf_counter() - started)
        self._reply(status, {"message": "hello"} if status == 200 else {"error": "injected fault"})

    def _reply(self, status: int, body: dict) -> None:
        self._send(status, json.dumps(body).encode(), "application/json")

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the client gave up waiting

    def log_message(self, *args) -> None:  # one line per request would drown the logs
        pass


def make_server(port: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"state": State()})
    return ThreadingHTTPServer((host, port), handler)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    port = int(os.environ.get("PORT", "8000"))
    logging.info("api listening on port %s", port)
    make_server(port).serve_forever()


if __name__ == "__main__":
    main()
