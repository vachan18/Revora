# Phase Verification and Quality Assurance Rules

These rules must be followed at all times. Do not begin the next phase until the current phase is verified.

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
9. **Ensure PR checks and resolve conflicts:** Make sure once the PR is raised that it passes all tests and CI checks successfully. If any merge conflicts arise, resolve them correctly and cleanly.

---

> [!IMPORTANT]
> **Do not begin the next phase until the current phase is verified.**

