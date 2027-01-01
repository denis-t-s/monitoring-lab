# TargetDown

**Severity:** critical

## What it means
Prometheus could not scrape a target for 1 minute. The process has stopped, is stuck or cannot be reached. The `job` label says which one.

## Check
```bash
docker compose ps -a                  # is the container running? did it exit?
docker compose logs --tail 50 api     # replace api with the job from the alert
curl -i http://localhost:8000/metrics # does it answer at all?
```
Prometheus shows the exact scrape error at http://localhost:9090/targets.

## Likely causes
The process crashed, was stopped, ran out of memory, or its address or port changed.

## Fix
`docker compose start api`. If it exits again, read the logs before restarting it a third time.

## Note
While this alert is active, `ProbeFailing` for the same service is muted on purpose: it is the same problem.
