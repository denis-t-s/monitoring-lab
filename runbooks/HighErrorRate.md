# HighErrorRate

**Severity:** critical

## What it means
More than 5% of requests have failed (HTTP 5xx) for 1 minute. Users are affected now.

## Check
1. Grafana, "Requests per second, by status": when did the errors start, and are all requests failing or only some?
2. What changed at that time (deploy, config, dependency)?
3. ```bash
   docker compose logs --since 10m api
   curl -s http://localhost:8000/fault
   ```

## Likely causes
A bad release, a failing dependency (database, another API), expired credentials, or a resource running out.

## Fix
Undo the last change first (roll back), investigate second. In the drill: `curl -X POST http://localhost:8000/fault/reset`.

## Escalate when
It is still firing 15 minutes after the first action, or the failure affects more than one service.
