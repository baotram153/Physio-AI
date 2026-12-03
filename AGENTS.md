# AGENTS.md

## Repository state

The authoritative Phase 1 implementation plan (stack, data model, AI module, UI spec, task order) is `.claude/plans/1794474763978-physio-ai-phase1.md`. Read it before building anything. Implement in its §9 order: scaffold → design system → data layer → auth/RBAC → onboarding → storage/jobs → AI module → clinician app → patient app → admin → PWA → landing → deployment → hardening.

All plan files for this repo live in `.claude/plans/` (Claude Code plan mode writes there via `plansDirectory` in `.claude/settings.json`) — save every new or revised plan there, never to the user-global `~/.claude/plans/` directory and never loose at the repo root.

Project slash commands in `.claude/commands/`: `/next` (implement the next unimplemented §9 task), `/validate` (lint + typecheck + unit tests), `/progress` (progress vs §9), `/reflect` (implement → independent review → revise loop). Subagents in `.claude/agents/`: `compliance-reviewer` checks changes against the rules below; `reflector` is the read-only reviewer `/reflect` calls.

## Stack (decided — do not relitigate)

- Monorepo (why, and when to revisit: `docs/adr/0001-monorepo.md`): `backend/` (FastAPI, Python 3.12, uv-locked) + `frontend/` (Next.js 15 App Router, TypeScript strict, frontend-only — no server actions, no API routes; all data via the FastAPI API)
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

## Monorepo conventions

Every fact has one home; link to it instead of copying it.

- **Boundary:** `backend/` and `frontend/` never import from each other. They meet only over HTTP and through the generated `frontend/src/lib/api-client/schema.d.ts`.
- **API shapes and enums come from the schema:** alias them as `components["schemas"]["X"]`. Never redeclare a request/response type or a role/status union on the frontend. The one sanctioned mirror is the middleware role→route map in `frontend/src/lib/auth.ts`, which must name its backend source (`backend/app/services/rbac/policy.py`).
- **Contract changes are atomic:** a Pydantic schema change, its `make gen-api` output and the UI that uses it go in the same commit. `.gen/` is scratch and stays ignored.
- **One entrypoint:** every command is a root `Makefile` target. README, `.claude/commands/*`, `.claude/launch.json` and CI call `make`, not the tools directly; add a target rather than documenting a raw command.
- **Shared config exists once, at the root:** one `.gitignore` (with per-app sections) and one `.env`, documented only by `.env.example`. No per-app `.gitignore`, `.env` or `.env.example`.
- **App config stays in its app:** backend deps and ruff/mypy/pytest config in `backend/pyproject.toml` + `uv.lock`; frontend deps and eslint/prettier/tsconfig in `frontend/`, with npm only (`package-lock.json`). No root `package.json` or `pyproject.toml`, and no second package manager's lockfile.
- **Docs:** rules → `AGENTS.md`; plans → `.claude/plans/`; agent commands and subagents → `.claude/commands/`, `.claude/agents/`; running and deploying → `README.md`; decisions and their reasons → `docs/adr/`.
- **Deployment (§9 task 13):** one Dockerfile per app (`backend/Dockerfile` builds the image for both `api` and `worker`); `docker-compose.yml` and `Caddyfile` at the root.
- **CI (when added):** filter jobs by path (`backend/**`, `frontend/**`), but run `make gen-api-check` and e2e when either app changes.
- **Commits:** scope single-app changes as `api` or `web` (e.g. `feat(api): …`); leave cross-cutting changes unscoped.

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
