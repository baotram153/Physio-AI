# Physio-AI

Clinician-supervised physiotherapy exercise prescription app:
assess → AI-recommend → clinician approves → patient exercises →
collect feedback → improve the next plan.

Phase 1 implementation plan (authoritative): `.claude/plans/1794474763978-physio-ai-phase1.md`.
Project constraints: `AGENTS.md`.

## Monorepo layout

- `backend/` — FastAPI (Python 3.12, uv-locked), SQLAlchemy 2 async, Procrastinate jobs, AI module
- `frontend/` — Next.js 15 App Router (frontend-only), Tailwind v4, generated API types
- All tooling goes through the root `Makefile` (the script contract, plan §1)
- Why one repo: `docs/adr/0001-monorepo.md`; the rules for working in it: `AGENTS.md` → "Monorepo conventions"

## Commands

| Command                | Purpose                                                |
| ---------------------- | ------------------------------------------------------ |
| `make dev-api`         | Run the FastAPI dev server (port 8000)                 |
| `make dev-web`         | Run the Next.js dev server (port 3000)                 |
| `make lint`            | ruff (backend) + eslint (frontend)                     |
| `make typecheck`       | mypy --strict (backend) + `tsc --noEmit` (frontend)    |
| `make test`            | pytest (backend) + vitest (frontend)                   |
| `make test-e2e`        | Playwright e2e (needs the Docker Compose stack)       |
| `make gen-api`         | Export OpenAPI schema → regenerate typed TS client     |
| `make db-upgrade`      | Apply Alembic migrations                               |
| `make db-seed`         | Seed demo data (clinic, roles, taxonomy, catalogue)    |

Generated API types (`frontend/src/lib/api-client/schema.d.ts`) are committed —
never hand-edit them; regenerate with `make gen-api`.

## Environment

Copy `.env.example` to `.env` at the repo root — it documents the full
environment contract (app, AI gateway, storage). With `HY_LLM_API_KEY` absent,
all AI paths run in mock mode (never an error state).

Full deployment runbook is added with the Docker Compose stack (§9 task 13).
