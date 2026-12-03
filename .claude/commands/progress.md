---
description: Report Phase 1 implementation progress against the plan's §9 task order
---

Inspect the repo and report a table of the 14 tasks from §9 of `.claude/plans/1794474763978-physio-ai-phase1.md`: status (done / in progress / not started) plus the evidence used.

Task → evidence hints:

| #   | Task            | Evidence                                                              |
| --- | --------------- | --------------------------------------------------------------------- |
| 1   | Scaffold        | `backend/pyproject.toml` + `frontend/package.json` + `Makefile`, `.env.example` with `HY_LLM_*` vars, committed `frontend/src/lib/api-client/schema.d.ts` |
| 2   | Design system   | `frontend/src/app/globals.css` tokens, glass utilities, `/design` showcase page |
| 3   | Data layer      | `backend/app/models/`, `backend/alembic/` migrations, `backend/scripts/seed.py` |
| 4   | Auth & RBAC     | `backend/app/core/security.py`, `require_role` dependency, `/login`, `/invite/[token]` |
| 5   | Onboarding      | onboarding wizard (resumable, ConsentRecord)                          |
| 6   | Storage + jobs  | `backend/app/storage/`, `backend/app/jobs/` (Procrastinate + JobRecord) |
| 7   | AI module       | `backend/app/ai/` (client, prompts, Pydantic schemas, jobs)            |
| 8   | Clinician app   | `frontend/src/app/clinician/` routes (dashboard, assessment, plan review) |
| 9   | Patient app     | `frontend/src/app/app/` routes (today, player, feedback)              |
| 10  | Admin           | `frontend/src/app/admin/` routes (users/clinics, catalogue CRUD)        |
| 11  | PWA             | Serwist config in `frontend/`, web manifest, offline shell             |
| 12  | Landing + legal | `frontend/src/app/page.tsx` hero, `/privacy`, `/terms`                |
| 13  | Deployment      | `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `Caddyfile` |
| 14  | Hardening       | rate limits, security headers, a11y pass                              |

Verify claims against actual files, not just presence of routes — e.g. for task 7, check `is_mock_mode()` and the mock-degradation path exist.
