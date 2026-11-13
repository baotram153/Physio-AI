SHELL := /bin/bash

.DEFAULT_GOAL := help
.PHONY: help lint typecheck test test-db test-e2e gen-api gen-api-check \
	db-upgrade db-seed dev-api dev-web

# The backend runs with PYTHONPATH unset: this machine's global environment
# (ROS) injects site-packages that break pytest plugin autoload.
BACKEND := cd backend && env -u PYTHONPATH uv run
FRONTEND := cd frontend && npm

help:
	@echo "Physio-AI — Makefile script contract (plan §1)"
	@echo "  make lint          ruff + eslint"
	@echo "  make typecheck     mypy --strict + tsc --noEmit"
	@echo "  make test          pytest + vitest"
	@echo "  make test-db       DB-level migration assertions (real test Postgres)"
	@echo "  make test-e2e      Playwright e2e (main flow + alternative flow 6)"
	@echo "  make gen-api       export FastAPI OpenAPI -> typed TS client (commit output)"
	@echo "  make gen-api-check verify committed codegen has no pending diff"
	@echo "  make db-upgrade     apply Alembic migrations"
	@echo "  make db-seed        seed demo data"
	@echo "  make dev-api        run the FastAPI dev server (port 8000)"
	@echo "  make dev-web        run the Next.js dev server (port 3000)"

lint:
	@$(BACKEND) ruff check .
	@$(FRONTEND) run lint

typecheck:
	@$(BACKEND) mypy
	@$(FRONTEND) exec -- tsc --noEmit

test:
	@$(BACKEND) pytest
	@$(FRONTEND) run test

test-db:
	@echo "make test-db: not yet available — lands with §9 task 3 (Alembic + DB-level assertions)"; exit 1

test-e2e:
	@$(FRONTEND) run test:e2e

gen-api:
	@$(BACKEND) python scripts/export_openapi.py
	@$(FRONTEND) exec -- openapi-typescript ../.gen/openapi.json --output src/lib/api-client/schema.d.ts

gen-api-check:
	@$(BACKEND) python scripts/export_openapi.py
	@$(FRONTEND) exec -- openapi-typescript ../.gen/openapi.json --output ../.gen/schema.check.d.ts
	@cmp .gen/schema.check.d.ts frontend/src/lib/api-client/schema.d.ts \
		&& echo "gen-api: committed types are up to date" \
		|| (echo "gen-api: pending diff — run 'make gen-api' and commit the result"; exit 1)

db-upgrade:
	@echo "make db-upgrade: not yet available — lands with §9 task 3 (Alembic migrations)"; exit 1

db-seed:
	@echo "make db-seed: not yet available — lands with §9 task 3 (seed script)"; exit 1

dev-api:
	@$(BACKEND) uvicorn app.main:app --reload --port 8000

dev-web:
	@$(FRONTEND) run dev
