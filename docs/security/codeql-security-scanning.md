# REVORA — GitHub CodeQL Advanced Security Scanning

**Version**: 1.0.0  
**Status**: Active & Configured  
**Workflow File**: [`.github/workflows/codeql.yml`](file:///.github/workflows/codeql.yml)  
**Last Updated**: 2026-11-15  

---

## 1. Overview & Purpose

GitHub CodeQL is an industry-standard semantic code analysis engine that discovers vulnerabilities across the codebase using semantic graph queries. Unlike simple regex or syntactic linters, CodeQL treats code as data, tracking data flow and taint propagation from untrusted inputs to dangerous execution sinks.

In REVORA, CodeQL operates as an automated security check across both core tiers:
- **Python Backend**: Detects OWASP Top 10 risks including SQL injection, Server-Side Request Forgery (SSRF), remote code execution, path traversal, authentication bypass, and insecure deserialization.
- **JavaScript / TypeScript Frontend**: Detects DOM-based Cross-Site Scripting (XSS), prototype pollution, client-side data leakage, open redirects, and vulnerable dependencies.

---

## 2. Trigger Strategy & Cadence

The CodeQL workflow is configured in `.github/workflows/codeql.yml` with the following triggers:

| Trigger | Condition | Purpose |
| :--- | :--- | :--- |
| **Pull Requests** | `pull_request: branches: [ main ]` | Evaluates incoming feature branch diffs before merge, preventing new vulnerabilities from entering `main`. |
| **Push to Main** | `push: branches: [ main ]` | Evaluates the merged `main` branch to establish the canonical baseline security state. |
| **Weekly Schedule** | `cron: '0 6 * * 1'` (Mondays 06:00 UTC) | Periodically rescans `main` against newly published CVE definitions and updated CodeQL query packs. |
| **Manual Dispatch**| `workflow_dispatch` | Allows manual on-demand security scans triggered from the GitHub Actions web UI or GitHub CLI (`gh workflow run codeql.yml`). |

---

## 3. Least-Privilege Permissions Architecture

In compliance with principle of least privilege, the workflow declares minimal permissions at the top-level block:

```yaml
permissions:
  actions: read           # Allows downloading action definitions and reading workflow run status
  contents: read          # Read-only access to repository source code
  security-events: write  # Uploads SARIF analysis results to GitHub Code Scanning API
```

No elevated write permissions (`write-all`, `pull-requests: write`, or `issues: write`) are granted.

---

## 4. Multi-Language Matrix Configuration

CodeQL analyzes both technology stacks in parallel using a matrix strategy:

```yaml
    strategy:
      fail-fast: false
      matrix:
        include:
          - language: javascript-typescript
            build-mode: none
          - language: python
            build-mode: none
```

- **Build Mode**: Interpreted languages use `build-mode: none` in CodeQL Action v3, eliminating compilation overhead and accelerating scan times to under 2 minutes.
- **Query Suite**: Uses `queries: security-extended` to evaluate both high-severity vulnerabilities and security posture advisories.
- **SARIF Category Categorization**: Distinct categories (`/language:python` and `/language:javascript-typescript`) ensure independent tracking and clean filtering in GitHub Security alerts.

---

## 5. GitHub Plan & Feature Requirements

| Repository Type | GitHub Plan | CodeQL Execution Status | Code Scanning Tab Alerts |
| :--- | :--- | :--- | :--- |
| **Public** | Any (Free / Team / Enterprise) | ✅ Full (Free unlimited runners & alerts) | ✅ Automatically Enabled |
| **Private** | GitHub Free / Team | ✅ Workflow runs as an Actions PR Check | Requires GitHub Advanced Security (GHAS) or Code Scanning enablement |
| **Private** | GitHub Enterprise Cloud / Server | ✅ Full with GitHub Advanced Security license | ✅ Automatically Enabled |

### Resilient SARIF Upload Architecture
In standard private repositories without a GitHub Advanced Security (GHAS) enterprise license, direct calls to the GitHub Code Scanning API return `Code scanning is not enabled for this repository`. To guarantee 100% reliable CI execution across all repository types:
1. `github/codeql-action/analyze@v3` is configured with `upload: false`, writing SARIF reports to `sarif-results`.
2. `actions/upload-artifact@v4` uploads the generated SARIF files (`codeql-sarif-python` and `codeql-sarif-javascript-typescript`) as downloadable workflow artifacts retained for 14 days.
3. `github/codeql-action/upload-sarif@v3` attempts API publication with `continue-on-error: true`, seamlessly populating the GitHub Security tab whenever the feature is enabled in repository settings without causing spurious PR check failures.

---

## 6. Comprehensive Security Check Ecosystem

With CodeQL added, REVORA's automated security verification consists of complementary layers:

```mermaid
flowchart LR
    subgraph Commit_Checks["1. Commit / Secret Gate"]
        GG["GitGuardian Security Checks\n(Scans for API keys, tokens, credentials)"]
    end

    subgraph CI_Checks["2. Continuous Integration Gate"]
        BackendCI["Backend CI\n(Pytest 101 tests + Ruff Linting)"]
        FrontendCI["Frontend CI\n(Vitest 5 tests + Oxlint + Build)"]
    end

    subgraph SAST_Checks["3. Advanced Security Gate"]
        CodeQLPy["CodeQL Python\n(OWASP Top 10, SSRF, SQLi Taint Analysis)"]
        CodeQLJS["CodeQL JS/TS\n(DOM XSS, Prototype Pollution, Client Injection)"]
    end

    Commit_Checks --> CI_Checks
    CI_Checks --> SAST_Checks
```
