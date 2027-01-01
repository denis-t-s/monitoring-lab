# ProbeFailing

**Severity:** critical

## What it means
A request from the outside (the blackbox exporter calling `/health`) has failed for 1 minute. The process may be running and still be unable to serve users.

## Check
```bash
curl -i http://localhost:8000/health   # what does a user get?
curl -s http://localhost:8000/fault    # is a drill switched on?

# Ask the blackbox exporter for a detailed probe log
docker compose exec prometheus wget -qO- \
  'http://blackbox:9115/probe?module=http_2xx&target=http://api:8000/health&debug=true'
```

## Likely causes
The service reports itself unhealthy (a dependency is down), a wrong status code, a timeout, DNS or network problems.

## Fix
Fix what `/health` reports. In the drill: `curl -X POST http://localhost:8000/fault/reset`.

## Why both this and TargetDown exist
`up` says whether Prometheus could read metrics. `probe_success` says whether the service answers the way a user needs. A service can be up and broken.
