.PHONY: up down logs errors latency unhealthy fix smoke

up:
	docker compose up -d --build

down:
	docker compose down

logs: ## your "pager"
	docker compose logs -f pager

errors latency unhealthy:
	@curl -fsS -X POST http://localhost:8000/fault/$@; echo

fix:
	@curl -fsS -X POST http://localhost:8000/fault/reset; echo

smoke:
	bash scripts/smoke_test.sh
