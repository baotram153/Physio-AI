---
description: Implement, critique, revise and verify code
argument-hint: "<task>"
---

Reflection Workflow

Execute the requested coding task ($ARGUMENTS) using a reflection-based development process.

## Phase 1: Generate

1. Understand the task and acceptance criteria.
2. Inspect relevant existing code.
3. Implement the solution.
4. Run relevant tests and collect their results.

## Phase 2: Reflect

Invoke the `reflector` subagent (`.claude/agents/reflector.md`) via the Agent tool with `subagent_type: reflector`.

Provide:
- Original task
- Acceptance criteria
- List of modified and new files
- Test results
- Relevant implementation context

Ask the reflector to independently review the implementation and return a structured verdict.

Wait for the review result before proceeding.

## Phase 3: Revise

If the reflector returns CHANGES_REQUESTED:

1. Evaluate each finding.
2. Fix confirmed problems.
3. Run relevant tests again.
4. Invoke the reflector for another review.

Allow a maximum of 5 reflection rounds.

## Phase 4: Finish

Stop when:
- The reviewer returns PASS and required tests pass, or
- The maximum review rounds have been reached.

Report:
- Changes made
- Review verdict
- Number of reflection rounds
- Test results
- Any unresolved issues

Never claim that tests passed unless executed successfully.
