---
description: Continue Phase 1 — implement the next unimplemented task from the plan's §9 order
argument-hint: "[task-number]"
---

Read `.claude/plans/1794474763978-physio-ai-phase1.md` (the authoritative Phase 1 plan) and `AGENTS.md` (non-negotiable constraints) first.

1. Determine the first task in the plan's §9 order (1–14) that is not yet implemented, by inspecting the repo — e.g. no `backend/pyproject.toml` → task 1 (scaffold); no `backend/alembic/` migrations → task 3 (data layer); no `backend/app/ai/` content → task 7 (AI module).
2. Implement that task exactly as its plan section specifies (§3 data model, §4 AI module, §6 UI), honoring every rule in `AGENTS.md`.
3. Do not skip ahead, relitigate stack decisions, or build anything on the Phase 1 out-of-scope list.
4. When done, run `/validate` and fix failures before reporting.

If $ARGUMENTS names a specific task number, implement that one instead (only if its predecessors are done).
