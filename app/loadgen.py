"""Send steady traffic to the API, so there is something to measure."""

from __future__ import annotations

import os
import time
import urllib.error
import urllib.request

TARGET = os.environ.get("TARGET_URL", "http://api:8000/")
PAUSE_SECONDS = float(os.environ.get("PAUSE_SECONDS", "0.2"))


def hit(url: str) -> None:
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            response.read()
    except (urllib.error.URLError, OSError):
        pass  # failures are expected during the drills; the API and Prometheus record them


def main() -> None:
    print(f"loadgen: calling {TARGET} every {PAUSE_SECONDS}s", flush=True)
    while True:
        hit(TARGET)
        time.sleep(PAUSE_SECONDS)


if __name__ == "__main__":
    main()
