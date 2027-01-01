"""Tests for the API and the pager. They start the real servers on free local ports."""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from prometheus_client import REGISTRY

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import api
import pager

# Local test traffic must not go through a proxy.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def serve(make_server):
    server = make_server(0, host="127.0.0.1")  # port 0 = pick a free one
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


@pytest.fixture
def api_url():
    server, url = serve(api.make_server)
    yield url
    server.shutdown()
    server.server_close()


@pytest.fixture
def pager_url():
    server, url = serve(pager.make_server)
    yield url
    server.shutdown()
    server.server_close()


def call(url, method="GET", body=None):
    request = urllib.request.Request(url, data=body, method=method)
    try:
        with OPENER.open(request, timeout=5) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def requests_total(status):
    value = REGISTRY.get_sample_value("app_http_requests_total", {"route": "/", "status": status})
    return value or 0.0


def test_healthy_by_default(api_url):
    assert call(f"{api_url}/")[0] == 200
    assert call(f"{api_url}/health")[0] == 200


def test_error_fault_fails_every_second_request_and_is_counted(api_url):
    before = requests_total("500")
    call(f"{api_url}/fault/errors", "POST")

    statuses = [call(f"{api_url}/")[0] for _ in range(10)]

    assert statuses.count(500) == 5
    assert requests_total("500") - before == 5


def test_unhealthy_fault_only_affects_the_health_check(api_url):
    call(f"{api_url}/fault/unhealthy", "POST")

    assert call(f"{api_url}/health")[0] == 503
    assert call(f"{api_url}/")[0] == 200


def test_latency_fault_slows_the_business_request(api_url, monkeypatch):
    slept = []
    monkeypatch.setattr(api.time, "sleep", slept.append)
    call(f"{api_url}/fault/latency", "POST")

    call(f"{api_url}/")

    assert slept == [api.EXTRA_LATENCY_SECONDS]


def test_reset_switches_every_fault_off(api_url):
    call(f"{api_url}/fault/errors", "POST")
    call(f"{api_url}/fault/unhealthy", "POST")

    status, body = call(f"{api_url}/fault/reset", "POST")

    assert status == 200
    assert json.loads(body) == {"active": []}
    assert call(f"{api_url}/health")[0] == 200


def test_unknown_routes_and_faults_are_404(api_url):
    assert call(f"{api_url}/nope")[0] == 404
    assert call(f"{api_url}/fault/explode", "POST")[0] == 404


def test_metrics_endpoint_exposes_the_series_the_rules_use(api_url):
    call(f"{api_url}/")

    status, body = call(f"{api_url}/metrics")

    assert status == 200
    assert 'app_http_requests_total{route="/",status="500"}' in body  # exists even with no errors
    assert "app_http_request_duration_seconds_bucket" in body


WEBHOOK = {
    "alerts": [
        {
            "status": "firing",
            "labels": {"alertname": "HighErrorRate", "severity": "critical", "service": "api"},
            "annotations": {"summary": "Too many errors", "runbook_url": "http://example/rb"},
        }
    ]
}


def test_pager_stores_and_returns_alerts(pager_url):
    status, _ = call(f"{pager_url}/alerts", "POST", json.dumps(WEBHOOK).encode())

    assert status == 200
    stored = json.loads(call(f"{pager_url}/alerts")[1])["alerts"]
    assert stored[-1]["alert"] == "HighErrorRate"
    assert stored[-1]["status"] == "firing"


def test_pager_line_is_readable_and_links_the_runbook():
    line = pager.format_record(pager.summarise(WEBHOOK)[0])

    assert line.startswith("[FIRING  ] HighErrorRate severity=critical service=api")
    assert "runbook: http://example/rb" in line


@pytest.mark.parametrize("body", [b"not json", b"[1, 2]", b""])
def test_pager_rejects_bad_payloads(pager_url, body):
    assert call(f"{pager_url}/alerts", "POST", body)[0] == 400
