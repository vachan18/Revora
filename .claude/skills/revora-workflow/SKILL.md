---
name: revora-workflow
description: REVORA ticket, verification, PR, CI, merge and bug-closing lifecycle. Load before starting any GitHub issue/ticket, before running final verification, before creating or updating a PR, before closing a bug, and after a merge.
---

# REVORA Ticket and PR Workflow

This is the step-by-step lifecycle referenced by [CLAUDE.md](../../../CLAUDE.md). The rules in CLAUDE.md always apply. This file adds the detailed procedure.

## Before Starting a Ticket

1. Identify the exact GitHub issue or project ticket.
2. Read the complete issue, acceptance criteria, comments, linked issues, and PR history.
3. Confirm the expected outcome and repository scope.
4. Inspect affected code and identify existing patterns or helpers.
5. Select relevant installed skills, tools, tests, and documentation.
6. Move the ticket from Backlog to In Progress before implementation. Leave it unchanged if it is already In Progress.
7. Assign the ticket to the developer (`vachan18` / `@me`). Every ticket worked on and solved must be assigned to that developer.
8. Do not begin if requirements are unclear; ask for clarification.

## GitHub Project and Issue Workflow

- Project: [Project 3](https://github.com/users/vachan18/projects/3)
- Keep Project 3 synchronized throughout development.
- Backlog: not started.
- In Progress: implementation or verification underway.
- Done: PR merged and issue closed.
- Never move a ticket to Done merely because code was written or a PR was created.
- Link every PR to the exact issue it resolves.
- Use `Closes #123` only for issues fully resolved by the PR.
- Link sub-issues to their parent epic and preserve direct parent-child relationships.
- Do not alter issue hierarchy unless the hierarchy itself is part of the request.

## Mandatory Verification

Never create a PR or report completion before all available relevant checks succeed.

### Initial Validation

- Review every modified, added, and deleted file.
- Check syntax, imports, dependencies, configuration, and generated artifacts.
- Confirm no secrets or debugging code remain.
- Run existing formatters and linters.

### Automated Validation

- Run relevant unit tests.
- Run integration and end-to-end tests.
- Run frontend and backend suites when applicable.
- Run build and type-check commands.
- Run migration checks for database changes.
- Run security, dependency, container, or browser checks when relevant.
- Re-run affected tests after every fix.

### End-to-End Validation

- Verify the original issue outcome.
- Exercise success and failure paths.
- Test authorization and tenant boundaries.
- Test empty, loading, invalid, timeout, and expiry states.
- Verify API and database behavior.
- Verify UI interactions in a real browser when applicable.
- Re-run regression tests after discovering bugs.

If infrastructure, credentials, external services, or tools are unavailable, report the exact limitation. Never claim an unexecuted test passed.

## Bug-Fix Testing Discipline

When testing finds an issue:

1. Investigate and identify the root cause.
2. Fix the underlying defect.
3. Add or update a focused regression test.
4. Re-run the affected test.
5. Re-run relevant regression suites.
6. Repeat until available validation is green.

Never hide, ignore, or soften test failures.

## Bug-Closing Ritual

Before closing any bug ticket, verify and document all of the following:

1. The fix is implemented and merged.
2. The root cause is understood and captured briefly.
3. Acceptance criteria and expected behavior are verified.
4. A regression check covers surrounding functionality.
5. Testing is completed in the appropriate environment: local, development, UAT, production, or the environment applicable to the bug.
6. Evidence is attached when available, such as a screenshot, recording, test log, or command result.
7. Release and changelog impact is considered.
8. Any follow-up work is created as separate tickets rather than left hidden inside the bug ticket.

A bug may be closed only after a final review confirms that every applicable item above is complete. Never close a bug based only on code implementation or PR creation.

## Pull Request Creation

Create a PR only after implementation and available verification are complete.

Before PR creation:

1. Review the complete diff.
2. Confirm only relevant files are changed.
3. Verify tests, lint, builds, security checks, and conflicts.
4. Remove accidental debugging code.
5. Confirm the correct base and compare branches.
6. Link the exact issue using `Closes #<issue-number>`.
7. Confirm no known implementation bug remains.

### PR Title

Use a clear imperative title and include the issue when useful:

- `fix(auth): replace fake sessions — closes #100`
- `feat(notifications): add notification preferences`

### PR Description

Use the repository PR template and include:

1. Overview
2. Problem and expected outcome
3. Implementation details
4. Files or modules changed
5. Features or fixes delivered
6. Testing and verification evidence
7. Screenshots or recordings when applicable
8. Related ticket with `Closes #<issue-number>`
9. Final summary

Every verification statement must include the actual command or workflow and actual result. Never use green-check marks for unexecuted checks.

## Pull Request and CI Validation

After creating a PR:

1. Confirm the PR URL and linked ticket.
2. Confirm the PR and its resolved/main ticket are both assigned to the developer (`vachan18` / `@me`).
3. Inspect mergeability and conflicts.
4. Confirm the correct base and head branches.
5. Monitor all required Actions, linters, tests, security, container, and dependency checks.
6. Investigate every failure.
7. Fix root causes and push corrected commits.
8. Re-run and verify all required checks.
9. Resolve merge conflicts only after understanding both sides.
10. Re-run affected tests after conflict resolution.

Never claim merge readiness while checks fail or merge conflicts remain. After checks pass and conflicts are resolved, provide the PR URL and ask the user to review and merge it manually.

## After PR Merging

Only after an authorized merge:

1. Verify the PR state is Merged.
2. Verify the issue state is Closed.
3. Verify the closing keyword and associated issue are correct.
4. Move the GitHub Project ticket to Done.
5. Report the merged PR and issue closure.

Do not move a ticket to Done after a closed-without-merge PR.

## Communication and Reporting

At ticket start, report:

- Ticket ID and title
- Current and requested status
- Understanding of the requirement
- Implementation approach

During implementation, update only for major progress, blockers, or decisions.

After implementation, report:

- Summary of changes
- Files or modules changed
- Bugs found and fixed
- Tests executed and exact results
- Remaining limitations

This report is required after every implementation, whether or not a PR follows. Head it with **✅ Implemented and verified** only when every available check passed; otherwise list what failed or could not run.

After PR creation, report:

- PR title and URL
- Linked issue
- CI status
- Merge-conflict status
- Current mergeability

Only provide this exact confirmation after all available required checks succeed:

**✅ All good to raise a PR!**

The confirmation must include implemented work and actual test evidence. Never use it for partial work or failed checks.

After a merge, report:

- Merged PR
- Closed issue
- Project ticket moved to Done

## Final Lifecycle

Backlog → understand requirements → move In Progress → inspect code and skills → plan → implement → review → end-to-end test → fix discovered bugs → re-run tests → green verification report → create PR → verify CI and conflicts → await user merge authorization → merge → verify issue closure → move Done
