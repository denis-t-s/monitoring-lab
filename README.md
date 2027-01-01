# monitoring-lab

[![CI](https://github.com/denis-t-s/monitoring-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/denis-t-s/monitoring-lab/actions/workflows/ci.yml)

A small monitoring and incident-response lab that runs with one command. A web service is watched by Prometheus, Grafana and Alertmanager. You **break it on purpose** and follow the problem from metric to alert to notification to runbook.

> Learning project. It practises the loop a NOC or SRE works in every day: detect, notify, diagnose, fix, write it down.

```mermaid
flowchart LR
    LG[load generator] -->|requests| API[api]
    PR[Prometheus] -->|scrapes /metrics| API
    PR -->|asks for a probe| BB[blackbox exporter]
    BB -->|GET /health| API
    PR -->|scrapes| NE[node exporter]
    GF[Grafana] -->|queries| PR
    PR -->|firing alerts| AM[Alertmanager]
    AM -->|webhook| PG[pager]
```

## Quick start

You need Docker with the Compose plugin. The commands assume Linux.

```bash
git clone https://github.com/denis-t-s/monitoring-lab.git
cd monitoring-lab
docker compose up -d --build
docker compose logs -f pager     # your "pager": leave this open in a second terminal
```

| What | Address |
| --- | --- |
| Grafana dashboard | http://localhost:3000/d/service-overview |
| Prometheus alerts | http://localhost:9090/alerts |
| Alertmanager | http://localhost:9093 |

The dashboard can be viewed without logging in. To edit, log in as `admin` / `admin` (change it with `GRAFANA_ADMIN_PASSWORD`). Stop everything with `docker compose down`.

## Break it on purpose

| Run | What goes wrong | Alert | Runbook |
| --- | --- | --- | --- |
| `make errors` | every second request returns HTTP 500 | `HighErrorRate` (critical) | [link](runbooks/HighErrorRate.md) |
| `make latency` | requests take 0.8 s longer | `HighLatency` (warning) | [link](runbooks/HighLatency.md) |
| `make unhealthy` | `/health` answers 503 | `ProbeFailing` (critical) | [link](runbooks/ProbeFailing.md) |
| `docker compose stop api` | the service is gone | `TargetDown` (critical), `ProbeFailing` muted | [link](runbooks/TargetDown.md) |

Repair with `make fix` (or `docker compose start api`). Expect about a minute and a half from breaking something to the notification. No `make`? Use `curl -X POST http://localhost:8000/fault/errors` (or `latency`, `unhealthy`, `reset`).

What the pager prints:

```text
[FIRING  ] HighErrorRate severity=critical service=api - More than 5% of requests to api are failing  runbook: https://github.com/denis-t-s/monitoring-lab/blob/main/runbooks/HighErrorRate.md
[RESOLVED] HighErrorRate severity=critical service=api - More than 5% of requests to api are failing
```

After a drill, write it up with the [incident template](incidents/TEMPLATE.md).

## What is inside

| Part | Job |
| --- | --- |
| `app/api.py` | The service under monitoring. Exposes its own metrics and has switchable faults |
| `app/loadgen.py` | Sends about five requests per second, so there is something to measure |
| `app/pager.py` | Stand-in for Slack or PagerDuty: receives and prints notifications |
| `prometheus/` | Scrape targets, recording rules, alert rules and their unit tests |
| `alertmanager/` | Grouping, repeat interval, muting, where to send |
| `blackbox/` | Outside-in HTTP probe |
| `grafana/` | Data source and dashboard provisioned from files, nothing to click |
| `runbooks/` | What to do for each alert |
| `scripts/smoke_test.sh` | End-to-end test: break, expect the alert, fix, expect "resolved" |

The host alerts (disk, memory) use node exporter, which describes the Linux machine that Docker runs on.

## Design decisions

- **Alert on what users feel.** Errors, latency and a failing probe come first; disk and memory are warnings.
- **One fault, one notification.** Each drill trips exactly one alert. When the whole service is down, the failing probe is muted so there is one page, not two.
- **Inside-out and outside-in.** `up` says Prometheus could read the metrics. `probe_success` says the service answers. A service can be up and broken.
- **`for: 1m` before paging**, so a single blip wakes nobody. It is short on purpose here; real systems tune it per service.
- **One definition per number.** Alerts and dashboard both use the same recording rules.
- **Series start at zero.** The error counter exists before the first error, so "no data" cannot look like "no errors".
- **Read-only filesystems are ignored** by the disk alert. They cannot fill up, and some are permanently "full".
- **Rules are code, so they are tested** with `promtool test rules`, including cases that must stay quiet.
- **Careful defaults.** Web ports are bound to `127.0.0.1`, the host filesystem is mounted read-only, the app runs as a non-root user, the monitoring images are pinned to exact versions and Dependabot proposes updates.

## Tests

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
ruff check . && pytest -q
docker run --rm -v "$PWD/prometheus:/prom:ro" --entrypoint promtool prom/prometheus:v3.13.7 test rules /prom/tests/alerts_test.yml
docker compose up -d --build && make smoke
```

CI does all of this on every push to `main` and every pull request, including starting the whole lab and breaking it.

## Limits

This is a lab, not production: no TLS, no login on Prometheus or Alertmanager, one copy of everything, anonymous Grafana access, and short time windows so that drills are quick. If Alertmanager itself goes down nobody is told; a real setup needs an outside watchdog for that.

## Next steps

- Send notifications to a real Slack or Teams channel
- Add logs with Loki, next to the metrics
- Replace fixed thresholds with SLO burn-rate alerts
- Deploy it to an Azure VM with Terraform

## License

[MIT](LICENSE)
