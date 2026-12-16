.PHONY: up down logs migrate api-dev worker web-dev install test lint observability seed-demo demo-overload demo-recovery

N ?= 1

install:
	cd backend && uv sync --locked --extra ml --extra dev --extra bench
	cd frontend && npm ci

up:
	docker compose up -d postgres s3 api web

down:
	docker compose down

logs:
	docker compose logs -f api web

migrate:
	cd backend && uv run --locked --env-file ../.env scenepeek migrate

api-dev:
	cd backend && uv run --locked --env-file ../.env scenepeek api --reload

worker:
	cd backend && for i in $$(seq 1 $(N)); do uv run --locked --env-file ../.env scenepeek worker & done; wait

web-dev:
	cd frontend && npm run dev

test:
	cd backend && uv run pytest -q

lint:
	cd backend && uv run ruff check scenepeek tests

observability:
	docker compose --profile observability up -d prometheus grafana

DEMO_URL ?= http://localhost:8000
DEMO_RATES ?= 6 15
DEMO_OUT ?= /tmp/scenepeek-overload.json

seed-demo:
	python3 scripts/seed_demo.py --url "$(DEMO_URL)"

demo-overload:
	backend/.venv/bin/python scripts/benchmark_search_load.py "$(DEMO_OUT)" --label local-demo --url "$(DEMO_URL)" --query-file demo/queries.json --rates $(DEMO_RATES) --samples 60 --repetitions 1

demo-recovery:
	cd backend && uv run --locked pytest -v tests/test_fencing.py::test_expired_checkpoint_upload_cannot_replace_new_owner_pointer tests/test_fencing.py::test_reaper_skips_a_fenced_row_and_recovers_other_jobs
