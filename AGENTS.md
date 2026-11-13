# AGENTS.md

## Repository state

The authoritative Phase 1 implementation plan (stack, data model, AI module, UI spec, task order) is `.kilo/plans/1794474763978-physio-ai-phase1.md`. Read it before building anything. Implement in its §9 order: scaffold → design system → data layer → auth/RBAC → onboarding → storage/jobs → AI module → clinician app → patient app → admin → PWA → landing → deployment → hardening.

All plan files for this repo live in `.kilo/plans/` — save every new or revised plan there, never to the user-global `~/.local/share/kilo/plans/` directory and never loose at the repo root.

Project commands in `.kilo/command/`: `/next` (implement the next unimplemented §9 task), `/validate` (lint + typecheck + unit tests), `/status` (progress vs §9). A `compliance-reviewer` subagent in `.kilo/agent/` checks changes against the rules below.

## Stack (decided — do not relitigate)

- Monorepo: `backend/` (FastAPI, Python 3.12, uv-locked) + `frontend/` (Next.js 15 App Router, TypeScript strict, frontend-only — no server actions, no API routes; all data via the FastAPI API)
- PostgreSQL 16 + SQLAlchemy 2 (async) + Alembic; Procrastinate for background jobs (deliberately no Redis)
- Backend session auth: argon2 + opaque hashed session tokens in Postgres + httpOnly Secure SameSite=Lax cookie (roles: `ADMIN | CLINICIAN | CONTENT_REVIEWER | PATIENT`; Better Auth/Auth.js/Clerk were explicitly rejected)
- Pydantic v2 on every server boundary (API, AI output, job payloads); zod remains client-side form UX only; API contract bridged to TypeScript via OpenAPI codegen (`make gen-api`, output committed)
- pytest (backend unit + DB-level) + Vitest (frontend utilities) + Playwright (e2e); Serwist PWA
- Tailwind v4 + shadcn/ui + Motion for the UI layer
- Docker Compose: `web` + `api` + `worker` (same backend image, Procrastinate consumer) + `postgres` + `minio` + `caddy`

## Non-negotiable architecture rules

- LLM output never becomes visible clinical state directly. It lands in a `PlanRevision`/assessment draft; clinician approval gates all patient visibility.
- All AI calls are server-side only (`backend/app/ai/`); the API key never reaches the browser or the Next.js server.
- No PHI in logs — log lengths/IDs, never content.
- `AuditLog` is append-only at two levels: the service layer only ever inserts audit rows, plus a Postgres `REVOKE UPDATE, DELETE` guard on the table.
- RBAC defense in depth: Next.js middleware does the cheap route-group guard (cookie presence + role→route map); the FastAPI `require_role` dependency is the authoritative check on every endpoint. Patients see only their own data; clinicians only patients in their clinic. The frontend never makes authorization decisions.
- Prompts are versioned in-repo under `backend/app/ai/prompts/` and reviewed like code.
- `backend/app/services/**` are pure domain logic: no FastAPI request machinery, no direct session access — explicit arguments / injected ports, so they stay unit-testable.
- The API is the single authority; the OpenAPI schema is generated from the Pydantic models and the TS types are generated from it (`make gen-api`) — never hand-write API types.

## AI gateway

- `openai` Python SDK (async) pointed at `https://hy-llm.bioturing.com/v1`, fully env-configured: `HY_LLM_BASE_URL`, `HY_LLM_API_KEY`, `HY_LLM_STT_MODEL`, `HY_LLM_CHAT_MODEL`. Never hardcode model names or endpoints — the gateway contract must be a config change, not code.
- The API key may be absent during dev: every AI path (STT, SOAP extraction, draft, revision) must degrade to mocked job results (`is_mock_mode()` in `backend/app/ai/config.py`), not error.
- LLM output is untrusted input: validate against Pydantic schemas, retry once on schema failure, then mark fields `needsManualInput` for the clinician.
- Plan generation post-validates server-side: exercise IDs exist and are `PUBLISHED`; dosage clamped to the catalogue's prescription parameters with violations flagged for clinician review.

## Design system

"Calm clinical editorial" (Mercury/Watershed-style): light mode only in Phase 1, cream `#F7F0E6` / navy `#17243A` / brand `#1D4ED8`, three-tier glass surfaces (`glass-subtle` / `glass` / `glass-strong`, with `solid-panel` for modals) over a gradient-mesh background, Newsreader for headings and titles, DM Sans for all other text. Keep colors as CSS variables (dark mode is deferred, not rejected). All Motion animations must respect `prefers-reduced-motion`; glass must fall back to an opaque surface under reduced transparency or when backdrop-filter is unsupported.

## Out of scope in Phase 1 (don't build)

Dark mode, email/SMS notifications, multi-language, native mobile apps, formal HIPAA certification, real-time collaboration, insurance/billing.

## Validation

Run via the Makefile script contract (plan §1):

- `make lint` (ruff + eslint) and `make typecheck` (mypy --strict + `tsc --noEmit`) must be clean.
- `make test` (pytest + vitest) must pass. pytest owns the domain-logic tests: AI schema validation (valid/invalid/needsManualInput), dosage clamping, diff computation, plan state machine, RBAC policy functions.
- `make gen-api-check` must report no pending diff — generated API types are committed.
- Playwright e2e (`make test-e2e`) covers exactly two flows: (a) main flow — invite → onboarding → assessment (mocked audio job) → generate draft → approve → patient logs feedback; (b) alternative flow 6 — request changes via prompt → diff shown → approve revised plan.
