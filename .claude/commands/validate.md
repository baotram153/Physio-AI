---
description: Run the Phase 1 validation plan (lint, typecheck, unit tests, codegen check; e2e only on request)
argument-hint: "[e2e]"
---

Phase 1 validation per plan §10, run via the Makefile script contract:

1. `make lint` — ruff (backend) + eslint (frontend); must be clean
2. `make typecheck` — mypy --strict (backend) + `tsc --noEmit` (frontend); must be clean
3. `make test` — pytest (backend: AI schema validation, dosage clamping, diff computation, plan state machine, RBAC policy functions) + vitest (frontend)
4. `make gen-api-check` — must report no pending diff (generated API types are committed)
5. Only when $ARGUMENTS includes `e2e`: `make test-e2e` — Playwright must cover exactly the main flow (invite → onboarding → mocked-audio assessment → generate draft → approve → patient logs feedback) and alternative flow 6 (request changes via prompt → diff shown → approve revised plan). E2e requires the Docker Compose stack (Postgres + MinIO) running.

If neither `backend/pyproject.toml` nor `frontend/package.json` exists, report that the project is not scaffolded and stop.
