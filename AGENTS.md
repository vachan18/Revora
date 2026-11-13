# Phase Verification and Quality Assurance Rules

These rules must be followed at all times. Do not begin the next phase until the current phase is verified.

## Strict Branching and Autonomous Pull Request Policy

- **Never push directly to `main`:** All changes, fixes, and features must strictly be committed and pushed to a dedicated feature branch (e.g., `feature/<task-name>`).
- **Autonomous PR Creation:** The agent must ALWAYS directly and automatically create the Pull Request via `gh pr create` or the GitHub API upon completing work on a feature branch. Never ask the user to manually create the PR.
- **Manual User Merge Only:** The agent must **NEVER** merge the Pull Request automatically (do not run `gh pr merge`, do not call GitHub merge APIs, and do not merge locally into `main`). Only the **USER** can manually press the Merge button on GitHub. The agent must raise the PR, verify that all CI/CD checks pass, provide the PR link to the user, and wait for the user's manual merge.
- **Pass all checks before merging:** The PR must pass all CI/CD pipelines, automated tests, and linters before merging into `main`.
- **Merge Conflicts Resolution:** If any merge conflicts arise, the agent must resolve them cleanly on the feature branch.

---

## Pre-Flight CI/CD Verification & Packaging Rules

- **CI Workflow and Dependency Parity:** Always verify that dependency extras, flags, and command syntax in `.github/workflows/` match `pyproject.toml` or `package.json` exactly (e.g. quoted install targets `pip install -e ".[test]"`).
- **Directory Context Alignment:** In monorepos or multi-directory projects, always ensure CI commands explicitly `cd` into the targeted module directory (e.g., `cd backend && pytest -v`) before invoking framework tools.
- **Pre-Push Simulation:** Before pushing any changes, verify locally that the exact workflow commands that run in CI pass cleanly without error.

---

## Mandatory Phase Verification Workflow

Before proceeding to the next phase, perform a complete verification of the current phase:

1. **Inspect all modified files:** Review every added, modified, or deleted file to ensure code quality, cleanliness, and correctness.
2. **Run all relevant tests:** Execute unit tests, integration tests, and linters across the project (frontend, backend, etc.).
3. **Identify and fix errors:** Resolve any test failures, compile errors, type check errors, or linting issues before moving forward.
4. **Check the acceptance criteria:** Verify that all phase requirements and deliverables match the established acceptance criteria.
5. **Update the relevant GitHub issues:** Keep issues up to date with progress, linked commits, and closing keywords when complete.
6. **Update the GitHub Project board:** Move relevant cards and task items to their appropriate status columns (In Progress, In Review, Done).
7. **Update project documentation:** Ensure READMEs, architectural docs, API specs, and phase logs reflect the changes made.
8. **Summarize completed and incomplete work:** Provide a clear summary detailing what was accomplished and what remains pending.
9. **Automatically Raise PR & Verify CI:** The agent automatically creates the PR and verifies all automated CI checks pass.

---

> [!IMPORTANT]
> **Do not begin the next phase until the current phase is verified.**
> **Never ask the user to manually raise a PR — the agent must always create the PR directly.**
> **Never merge a PR automatically — only the USER can manually press Merge on GitHub.**
> **Never push directly to `main` — always create a feature branch, raise a PR, and verify checks first.**
