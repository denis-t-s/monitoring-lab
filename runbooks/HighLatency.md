# HighLatency

**Severity:** warning

## What it means
The slowest 5% of requests take longer than 500 ms. The service works, but users notice.

## Check
```bash
curl -s -o /dev/null -w '%{time_total}s\n' http://localhost:8000/   # feel it yourself
curl -s http://localhost:8000/fault                                  # is a drill switched on?
```
In Grafana compare the latency panel with requests per second, host CPU and memory. Did traffic rise, or did the machine run out of something?

## Likely causes
A slow dependency, not enough CPU or memory, a traffic spike, or a change that made a request do more work.

## Fix
Remove the bottleneck or roll back the change. In the drill: `curl -X POST http://localhost:8000/fault/reset`.

## Escalate when
Latency keeps growing, or errors start as well.
