#!/usr/bin/env bash
#
# End-to-end test of the alert chain: break the API, wait for the alert to reach
# the pager, fix it, wait for the "resolved" notification.
#
#   docker compose up -d --build && ./scripts/smoke_test.sh
#
# Needs curl and jq. Takes about four minutes.
set -euo pipefail

API=${API_URL:-http://localhost:8000}
PROM=${PROM_URL:-http://localhost:9090}
PAGER=${PAGER_URL:-http://localhost:9000}
GRAFANA=${GRAFANA_URL-http://localhost:3000} # set to empty to skip the Grafana checks
TIMEOUT=${TIMEOUT:-240}

say() { printf '==> %s\n' "$*"; }

# wait_for <description> <command...>: retry until the command succeeds.
wait_for() {
    local what=$1
    shift
    local deadline=$((SECONDS + TIMEOUT))
    say "waiting for $what"
    until "$@" > /dev/null 2>&1; do
        if ((SECONDS >= deadline)); then
            echo "TIMEOUT: $what did not happen within ${TIMEOUT}s" >&2
            return 1
        fi
        sleep 3
    done
    say "ok: $what"
}

prom_query() { curl -fsS --get "$PROM/api/v1/query" --data-urlencode "query=$1"; }
prom_has() { prom_query "$1" | jq -e '.data.result | length > 0'; }

all_targets_up() {
    prom_query 'count(up == 1) == count(up)' | jq -e '.data.result | length > 0'
}

pager_count() { # pager_count <alert name> <firing|resolved>
    curl -fsS "$PAGER/alerts" | jq --arg a "$1" --arg s "$2" \
        '[.alerts[] | select(.alert == $a and .status == $s)] | length'
}

pager_got_new() { # pager_got_new <alert name> <status> <count seen before>
    local now
    now=$(pager_count "$1" "$2") && ((now > $3))
}

grafana_has_dashboard() {
    curl -fsS "$GRAFANA/api/dashboards/uid/service-overview" | jq -e '.dashboard.title == "Service overview"'
}

grafana_datasource_works() {
    curl -fsS -u "admin:${GRAFANA_ADMIN_PASSWORD:-admin}" \
        "$GRAFANA/api/datasources/uid/prometheus/health" | jq -e '.status == "OK"'
}

# Always leave the API healthy, even when the test fails.
trap 'curl -fsS -X POST "$API/fault/reset" > /dev/null 2>&1 || true' EXIT

wait_for "Prometheus to be ready" curl -fsS "$PROM/-/ready"
wait_for "all scrape targets to be up" all_targets_up
wait_for "traffic to show up in the SLI" prom_has 'api:http_requests:rate1m > 0'

if [[ -n $GRAFANA ]]; then
    wait_for "Grafana to load the provisioned dashboard" grafana_has_dashboard
    wait_for "Grafana to reach Prometheus" grafana_datasource_works
fi

# Count what the pager already has, so an earlier run cannot satisfy this one.
wait_for "the pager to be ready" curl -fsS "$PAGER/alerts"
fired_before=$(pager_count HighErrorRate firing)
resolved_before=$(pager_count HighErrorRate resolved)

say "breaking the API: every second request will fail"
curl -fsS -X POST "$API/fault/errors" > /dev/null

wait_for "HighErrorRate to fire" prom_has 'ALERTS{alertname="HighErrorRate", alertstate="firing"}'
wait_for "the pager to receive the alert" pager_got_new HighErrorRate firing "$fired_before"

say "fixing the API"
curl -fsS -X POST "$API/fault/reset" > /dev/null

wait_for "the pager to receive the resolved notification" \
    pager_got_new HighErrorRate resolved "$resolved_before"

say "PASS: fault -> alert -> notification -> recovery all worked"
