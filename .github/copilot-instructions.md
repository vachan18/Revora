# REVORA Copilot Instructions

Follow [../CLAUDE.md](../CLAUDE.md) exactly as the canonical repository-wide engineering, testing, Git, GitHub, PR, and ticket-lifecycle rules.

These rules apply to every person and agent working in REVORA, including maintainers, reviewers, Copilot, Claude, Codex, Cursor, and other coding tools.

Do not create a conflicting instruction set. Task-specific user requests may override individual rules only when they are explicit.

Only a human person may merge a pull request. Never click Merge, run `gh pr merge`, call a merge API, or merge locally into `main`; wait for the user's explicit authorization to do each specific merge.

Before closing a bug, verify and document: merge/completion, root cause, acceptance criteria, surrounding regression coverage, applicable environment testing, evidence, release/changelog impact, and any separate follow-up tickets.
