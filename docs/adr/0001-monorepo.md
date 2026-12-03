# ADR 0001 — Keep backend and frontend in one repository

- **Status:** Accepted
- **Date:** 2026-12-03
- **Working rules:** `AGENTS.md` → "Monorepo conventions" (this file records the
  decision and why; AGENTS.md holds the rules, so they are not repeated here)

## Context

Physio-AI has a FastAPI backend (`backend/`) and a Next.js frontend
(`frontend/`). The question was whether to split them into two repositories.

How tightly the two halves are coupled today:

- **Generated API contract.** Pydantic models are the only source of the API
  shape. `make gen-api` turns them into `frontend/src/lib/api-client/schema.d.ts`
  (committed), and `make gen-api-check` fails when the committed types are stale.
- **End-to-end tests span both apps.** Both Playwright flows (invite → onboarding
  → assessment → approve → patient feedback; request changes → diff → approve)
  need the backend and frontend at the same commit.
- **One release unit.** One Docker Compose stack (`web`, `api`, `worker`,
  `postgres`, `minio`, `caddy`), one root `Makefile`, one `.env` contract.
- **Shared rules.** No PHI in logs, RBAC defense in depth and clinician-gated AI
  output apply to both sides and are enforced from one `AGENTS.md`, one plan and
  one compliance reviewer.
- **Small team** with no separate frontend and backend owners.

## Decision

Keep a single repository with `backend/` and `frontend/` as independent apps
that talk only over HTTP and through the generated types.

A monorepo is not a less professional choice; FastAPI's own full-stack template
uses the same layout. One repo versus two is a trade-off driven by team
structure and coupling.

## Consequences

**Gained**

- A backend schema change, the regenerated types and the UI that uses them land
  in one commit and one review, so the contract cannot drift between repos.
- E2E tests always run against a matching backend and frontend.
- One place for tooling, env, docs and agent rules.

**Costs we accept** (each is contained by a rule in `AGENTS.md` → "Monorepo
conventions")

- CI would run both apps' checks on every change → path-filtered CI.
- Both apps' history shares one log → commit scopes `api` / `web`.
- The apps could start reaching into each other or duplicating each other's
  types and config → the boundary and single-source rules. Keeping that
  boundary is also what keeps a later split cheap.

## When to revisit

Reconsider splitting if any of these becomes true:

- Separate teams own the frontend and backend and need different release
  schedules.
- The API gains other consumers (a native mobile app, third-party integrations)
  and has to be versioned as a product of its own.
- Some contributors must see only part of the code.
- CI time or repository size becomes a real problem.

A split would not lose history: `git filter-repo --subdirectory-filter backend`
(or `frontend`) extracts either app with its commits.
