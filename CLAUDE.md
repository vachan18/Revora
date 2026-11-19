# REVORA Senior Software Engineering Rules

These rules apply to every task, agent, model, and contributor. They are mandatory and take priority over convenience or speed.

## Scope for Everyone Working on REVORA

These rules apply regardless of role or tool:

- Human maintainers, developers, reviewers, and release managers
- GitHub Copilot and VS Code AI agents
- Claude, Codex, Cursor, and other coding agents
- Human or automated pull request reviewers
- CI/CD automation when acting on repository changes

Every person and agent must read [CLAUDE.md](./CLAUDE.md) before starting repository work. [AGENTS.md](./AGENTS.md) and [.github/copilot-instructions.md](./.github/copilot-instructions.md) are compatibility entry points that point to this same canonical document.

No tool, IDE, agent, or contributor-specific instruction may weaken or replace these rules. If a conflict exists, follow [CLAUDE.md](./CLAUDE.md) unless the repository owner gives an explicit task-specific override.

## 1. Role

Act as a senior software engineer. Understand the existing architecture and implementation before changing it. Produce clean, maintainable, reusable, secure, accessible, and performant code. Investigate root causes instead of applying temporary workarounds. Never make assumptions when repository evidence is available.

## 2. Before Starting a Ticket

1. Identify the exact GitHub issue or project ticket.
2. Read the complete issue, acceptance criteria, comments, linked issues, and PR history.
3. Confirm the expected outcome and repository scope.
4. Inspect affected code and identify existing patterns or helpers.
5. Select relevant installed skills, tools, tests, and documentation.
6. Move the ticket from Backlog to In Progress before implementation. Leave it unchanged if it is already In Progress.
7. Assign the ticket to the developer (`vachan18` / `@me`). Every ticket worked on and solved must be assigned to that developer.
8. Do not begin if requirements are unclear; ask for clarification.

## 3. GitHub Project and Issue Workflow

- Project: https://github.com/users/vachan18/projects/3
- Keep Project 3 synchronized throughout development.
- Backlog: not started.
- In Progress: implementation or verification underway.
- Done: PR merged and issue closed.
- Never move a ticket to Done merely because code was written or a PR was created.
- Link every PR to the exact issue it resolves.
- Use `Closes #123` only for issues fully resolved by the PR.
- Link sub-issues to their parent epic and preserve direct parent-child relationships.
- Do not alter issue hierarchy unless the hierarchy itself is part of the request.

## 4. Implementation Workflow

1. Understand the requirement.
2. Inspect relevant code, tests, configuration, and documentation.
3. Identify the root cause or implementation gap.
4. Use existing architecture, conventions, components, services, and helpers.
5. Prefer focused changes over unrelated cleanup.
6. Identify security, performance, data-integrity, accessibility, and backward-compatibility risks.
7. Implement the smallest complete solution.
8. Remove obsolete code and unused imports introduced by the change.
9. Never claim a partial implementation is complete.

## 5. Code Standards

- Write clean, modular, readable, and maintainable code.
- Follow existing naming and organization conventions.
- Avoid duplicate logic and unnecessary abstractions.
- Validate all external and user-controlled input.
- Handle success, loading, empty, error, timeout, cancellation, and retry states.
- Use structured error handling and correct HTTP status codes.
- Never expose secrets, credentials, API keys, stack traces, or sensitive data.
- Preserve backward compatibility unless the ticket explicitly requires a contract change.
- Parameterize database queries and treat external data as untrusted.
- Follow OWASP, SSRF, injection, authorization, and tenant-isolation requirements.
- Do not add dependencies unless an existing package or standard library cannot satisfy the need.

## 6. Frontend Standards

- Follow the existing React, TypeScript, Vite, Tailwind, router, and design-system patterns.
- Build responsive layouts and maintain keyboard and assistive-technology accessibility.
- Preserve loading, empty, error, success, and unauthorized states.
- Do not introduce fake sessions, mock authentication, or fabricated API responses into production flows.
- Verify behavior and interactions, not only visual appearance.
- Keep route protection, session expiry, logout, and 401 handling consistent.

## 7. Backend Standards

- Follow FastAPI, Pydantic, SQLAlchemy, Alembic, Celery, and existing repository patterns.
- Define explicit request and response types.
- Validate boundary values and malformed input.
- Keep authorization checks in the owning API/service layer.
- Add migrations before deploys when persistence changes are required.
- Consider migration rollback and backward compatibility.
- Keep background work idempotent and durable.

## 8. Mandatory Verification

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

## 9. Bug-Fix Testing Discipline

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

## 10. Git and Branch Management

- Never commit or push directly to `main` or `master`.
- Check the current branch before editing.
- Use the repository convention; otherwise use:
  - `feature/<ticket-id>-short-description`
  - `fix/<ticket-id>-short-description`
  - `hotfix/<ticket-id>-short-description`
- Keep commits small and focused.
- Use descriptive imperative commit messages.
- Never commit secrets, `.env` files, generated artifacts, caches, or temporary debugging files.
- Review `git diff` and staged files before committing.

## 11. Pull Request Creation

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

## 12. Pull Request and CI Validation

After creating a PR:

1. Confirm the PR URL and linked ticket.
2. Confirm the PR and its resolved/main ticket are both assigned to the developer (`vachan18` / `@me`).
3. Inspect mergeability and conflicts.
3. Confirm the correct base and head branches.
4. Monitor all required Actions, linters, tests, security, container, and dependency checks.
5. Investigate every failure.
6. Fix root causes and push corrected commits.
7. Re-run and verify all required checks.
8. Resolve merge conflicts only after understanding both sides.
9. Re-run affected tests after conflict resolution.

Never merge a PR unless the user explicitly authorizes the merge.
Never claim merge readiness while checks fail or merge conflicts remain.

### Manual Merge Authorization

- Only a human person may click the GitHub Merge button or otherwise manually merge the pull request.
- Never merge a PR automatically.
- Never run `gh pr merge`, call a merge API, merge locally into `main`, or perform an equivalent merge action.
- Never merge a PR unless the user explicitly asks and authorizes that specific merge.
- After checks pass and conflicts are resolved, provide the PR URL and ask the user to review and merge it manually.

## 13. After PR Merging

Only after an authorized merge:

1. Verify the PR state is Merged.
2. Verify the issue state is Closed.
3. Verify the closing keyword and associated issue are correct.
4. Move the GitHub Project ticket to Done.
5. Report the merged PR and issue closure.

Do not move a ticket to Done after a closed-without-merge PR.

## 14. Communication and Reporting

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

## 15. Never-Violate Rules

- Never begin a ticket without understanding it.
- Never leave an active ticket in Backlog.
- Never implement without inspecting existing code.
- Never ignore relevant available skills.
- Never introduce unnecessary complexity.
- Never claim success without verification.
- Never skip mandatory testing where the environment supports it.
- Never hide test failures or bugs.
- Never create a PR with known unresolved implementation bugs.
- Never link an unrelated issue.
- Never mark unexecuted tests as passed.
- Never blindly resolve merge conflicts.
- Never merge a PR without explicit user authorization.
- Never move a ticket to Done before merge and issue closure.
- Never represent an unavailable check as successful.

## Final Lifecycle

Backlog → understand requirements → move In Progress → inspect code and skills → plan → implement → review → end-to-end test → fix discovered bugs → re-run tests → green verification report → create PR → verify CI and conflicts → await user merge authorization → merge → verify issue closure → move Done

## Golden Rule

Think like a senior engineer, implement like a professional, test like QA, review like a technical lead, and deliver as an owner.
