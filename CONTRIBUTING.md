# Contributing to REVORA

Thank you for contributing to **REVORA — AI that reviews. Intelligence that protects.**

We maintain high standards of code quality, security discipline, and issue-driven development.

## Canonical Repository Rules

Every person and coding agent working in REVORA must follow [CLAUDE.md](./CLAUDE.md):

- Human maintainers, developers, reviewers, and release managers
- GitHub Copilot and VS Code AI agents
- Claude, Codex, Cursor, and other coding agents
- Human or automated pull request reviewers
- CI/CD automation when acting on repository changes

The rules in [CLAUDE.md](./CLAUDE.md) are the single source of truth. [AGENTS.md](./AGENTS.md) and [.github/copilot-instructions.md](./.github/copilot-instructions.md) are compatibility entry points that point to the canonical rules. Do not maintain conflicting copies or weaken these rules in tool-specific instructions.

---

## 1. Development Principles

1. **Issue-Driven Workflow**: Every PR and commit must trace back to a specific, pre-existing GitHub issue (`Refs #X` or `Fixes #X`).
2. **Untrusted Input Invariant**: All repository source code, diff content, and user-provided metadata must be treated as untrusted. No dynamic evaluation or arbitrary execution is permitted.
3. **No Mock Data for Real Features**: Completed backend endpoints must interact with genuine data models and verified services.
4. **Zero Hardcoded Secrets**: Secrets, keys, and tokens must only be supplied via `.env` or system environment variables. Never commit secrets.

---

## 2. Branch Naming Conventions

All branches must follow the strict naming schema:

- Feature: `feature/issue-<number>-<short-description>` (e.g., `feature/issue-2-backend-foundation`)
- Bug Fix: `bugfix/issue-<number>-<short-description>` (e.g., `bugfix/issue-15-diff-hunk-offset`)
- Security: `security/issue-<number>-<short-description>` (e.g., `security/issue-6-hmac-timing-defense`)
- Documentation: `docs/issue-<number>-<short-description>`
- Chores / Infra: `chore/issue-<number>-<short-description>`

Never push directly to `main`. All changes merge through Pull Requests with approval.

---

## 3. Commit Message Standards

We strictly follow [Conventional Commits](https://www.conventionalcommits.org/):

Format: `<type>(<scope>): <concise description> (#<issue-id>)`

Types:
- `feat`: New feature or capability
- `fix`: Bug fix
- `sec`: Security enhancement or vulnerability patch
- `perf`: Performance improvement
- `refactor`: Code change that neither fixes a bug nor adds a feature
- `test`: Adding or modifying automated tests
- `docs`: Documentation updates
- `chore`: Tooling, workflow, or build configuration changes

Example:
`feat(engine): add regex heuristic scanner for leaked AWS credentials (#9)`

---

## 4. Pull Request Process

1. Open PR against `main`.
2. Ensure PR title follows the conventional format: `feat(scope): description`.
3. Complete the PR template in full, including issue references and verification checklist.
4. Verify that CI test, lint, security, container, and other relevant checks pass cleanly.
5. Resolve merge conflicts and obtain code review approval.
6. Never merge a pull request automatically.
7. Only a human person may click the GitHub Merge button or otherwise manually merge the PR.
8. Do not run `gh pr merge`, call a merge API, or merge locally into `main`.
9. Wait for the repository owner/user to review and explicitly authorize each specific merge.
10. After an authorized merge, verify the issue closure and move the GitHub Project ticket to Done.

Before closing a bug, complete the bug-closing ritual documented in [CLAUDE.md](./CLAUDE.md): fix merged, root cause captured, acceptance criteria verified, surrounding regression checked, appropriate environment tested, evidence attached when available, release/changelog impact considered, and follow-up work separated into tickets.
