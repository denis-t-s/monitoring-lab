"""Stand-in for Slack / Teams / PagerDuty: receives Alertmanager webhooks and prints them.

    POST /alerts   the webhook Alertmanager calls
    GET  /alerts   what has arrived so far, as JSON (used by the smoke test)

Watch it live with:  docker compose logs -f pager
"""

from __future__ import annotations

import json
import logging
import os
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_KEPT = 200
MAX_BODY_BYTES = 1_000_000


def summarise(payload: dict) -> list[dict]:
    """Turn an Alertmanager webhook payload into one small record per alert."""
    records = []
    for alert in payload.get("alerts", []):
        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})
        records.append(
            {
                "status": alert.get("status", "unknown"),  # "firing" or "resolved"
                "alert": labels.get("alertname", "?"),
                "severity": labels.get("severity", "?"),
                "service": labels.get("service", "?"),
                "summary": annotations.get("summary", ""),
                "runbook": annotations.get("runbook_url", ""),
            }
        )
    return records


def format_record(record: dict) -> str:
    line = (
        f"[{record['status'].upper():8}] {record['alert']} "
        f"severity={record['severity']} service={record['service']} - {record['summary']}"
    )
    if record["status"] == "firing" and record["runbook"]:
        line += f"  runbook: {record['runbook']}"
    return line


class Handler(BaseHTTPRequestHandler):
    received: deque  # set by make_server()
    lock: threading.Lock

    def do_POST(self) -> None:
        if self.path != "/alerts":
            self._reply(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY_BYTES:
                raise ValueError("bad Content-Length")
            records = summarise(json.loads(self.rfile.read(length)))
        except (ValueError, AttributeError):
            self._reply(400, {"error": "expected an Alertmanager JSON payload"})
            return
        with self.lock:
            self.received.extend(records)
        for record in records:
            logging.info(format_record(record))
        self._reply(200, {"received": len(records)})

    def do_GET(self) -> None:
        if self.path != "/alerts":
            self._reply(404, {"error": "not found"})
            return
        with self.lock:
            snapshot = list(self.received)
        self._reply(200, {"alerts": snapshot})

    def _reply(self, status: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args) -> None:
        pass


def make_server(port: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    state = {"received": deque(maxlen=MAX_KEPT), "lock": threading.Lock()}
    return ThreadingHTTPServer((host, port), type("BoundHandler", (Handler,), state))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    port = int(os.environ.get("PORT", "9000"))
    logging.info("pager listening on port %s", port)
    make_server(port).serve_forever()


if __name__ == "__main__":
    main()
