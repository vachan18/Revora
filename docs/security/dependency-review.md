# REVORA — Dependency Review & Supply Chain Security Specification

## 1. Executive Summary

This specification documents the configuration, architecture, and operation of **GitHub Check 7: Dependency Review Security** (`.github/workflows/dependency-review.yml`) for the REVORA platform. 

Modern software applications are composed predominantly of third-party open-source dependencies. Securing the dependency supply chain against known vulnerabilities (CVEs), malicious package takeovers, typosquatting, and restrictive copyleft licensing is a core operational requirement for REVORA.

---

## 2. Protected Ecosystems & Target Manifests

The dependency review security engine automatically monitors and evaluates dependencies across both the backend and frontend services:

| Ecosystem | Manifest / Lockfile | Package Manager | Primary Database | Scanner Tooling |
| :--- | :--- | :--- | :--- | :--- |
| **Python** | `backend/pyproject.toml`<br>`backend/requirements.txt`<br>`backend/requirements-dev.txt` | `pip` / `hatchling` | PyPA Advisory DB<br>GitHub Advisory DB<br>OSV | `pip-audit`<br>Google OSV-Scanner<br>`actions/dependency-review-action` |
| **JavaScript / TypeScript** | `frontend/package.json`<br>`frontend/package-lock.json` | `npm` | npm Advisory DB<br>GitHub Advisory DB<br>OSV | `npm audit`<br>Google OSV-Scanner<br>`actions/dependency-review-action` |

---

## 3. Workflow Architecture (`.github/workflows/dependency-review.yml`)

The workflow operates under a resilient dual-layer architecture to provide both native GitHub pull request diff annotations and plan-independent vulnerability gating.

### Triggers & Events
- **Pull Requests**: Runs on any pull request targeting the `main` branch.
- **Manual Dispatch**: Supports `workflow_dispatch` for on-demand security evaluations.

### Least-Privilege Permissions
In accordance with least-privilege security principles:
```yaml
permissions:
  contents: read          # Read access to pull request code and manifests
  pull-requests: write    # Post automated dependency review feedback on PR diffs
  security-events: write  # Upload security advisories where supported
```

### Action Commit Pinning
To defend against compromised third-party GitHub Actions, all external actions are pinned to immutable, verified commit SHAs:
- `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` (`v4.2.2`)
- `actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065` (`v5.3.0`)
- `actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020` (`v4.2.0`)
- `actions/dependency-review-action@5a2ce3f5b92ee19cbb1541a4984c76d921601d7c` (`v4.3.4`)

---

## 4. Multi-Layer Scanning Strategy

```
                                      ┌────────────────────────────────────────────────────────┐
                                      │ Pull Request Opened targeting 'main'                   │
                                      └──────────────────────────┬─────────────────────────────┘
                                                                 │
                                    ┌────────────────────────────┴───────────────────────────┐
                                    ▼                                                        ▼
      ┌───────────────────────────────────────────────────────┐  ┌───────────────────────────────────────────────────────┐
      │ Job 1: GitHub Native Dependency Review                │  │ Job 2: Dependency Vulnerability & License Audit       │
      ├───────────────────────────────────────────────────────┤  ├───────────────────────────────────────────────────────┤
      │ • actions/dependency-review-action@v4                 │  │ • Google OSV-Scanner v1.9.2                           │
      │ • Evaluates PR dependency delta                       │  │ • PyPA pip-audit (backend/pyproject.toml)             │
      │ • In-line PR comments on newly introduced CVEs        │  │ • npm audit --audit-level=high                        │
      │ • Continues gracefully if GHAS is unlicensed on repo  │  │ • License policy enforcement (reject copyleft GPL)    │
      └───────────────────────────────────────────────────────┘  └───────────────────────────────────────────────────────┘
                                                                 │
                                                                 ▼
                                      ┌────────────────────────────────────────────────────────┐
                                      │ Enforcement Gate: Fails PR if High/Critical Vuln found │
                                      │ Publishes Step Summary Report to GitHub Actions UI     │
                                      └────────────────────────────────────────────────────────┘
```

### Layer 1: GitHub Native Dependency Review (`actions/dependency-review-action`)
- **Differential Scanning**: Compares the head branch against the base branch, reviewing only newly introduced or upgraded dependencies.
- **Fail Threshold**: `high` (flags CVSS 7.0–10.0 vulnerabilities).
- **PR Commenting**: Summarizes newly introduced vulnerabilities directly inside the pull request discussion when policy violations occur.
- **License Policy Check**: Enforces restrictions against `GPL-1.0`, `GPL-2.0`, `GPL-3.0`, `AGPL-1.0`, `AGPL-3.0`, `LGPL-2.0`, `LGPL-2.1`, `LGPL-3.0`.

### Layer 2: Google OSV-Scanner & Ecosystem Security Audit
- **Full Manifest & Lockfile Auditing**: Evaluates both direct and transitive dependency closures against the Open Source Vulnerability (OSV) database curated by Google, PyPA, RustSec, and Go security teams.
- **Python Audit**: Uses `pip-audit` to inspect installed packages and `backend/pyproject.toml` against the official Python Packaging Authority vulnerability database.
- **Frontend Audit**: Runs `npm audit --audit-level=high` against `frontend/package-lock.json`.
- **License Compliance Verification**: Inspects all packages with `license-checker` and verifies that 100% of licenses conform to approved permissive standards (`MIT`, `Apache-2.0`, `ISC`, `BSD-2-Clause`, `BSD-3-Clause`, `PSF-2.0`, `0BSD`, `CC0-1.0`, `MPL-2.0`, `BlueOak-1.0.0`, `MIT-0`).

---

## 5. Compatibility & Private Repository Plan Assessment

### Context & Limitation
- GitHub's native `dependency-review-action` interacts with GitHub's Dependency Graph API (`/repos/{owner}/{repo}/dependency-graph/compare/{base}...{head}`).
- For **private** repositories, this API requires an active **GitHub Advanced Security (GHAS)** license. On standard GitHub Free or Team plans, private repositories return HTTP 403/404 (`Dependency review is not supported on this repository`).
- For **public** repositories, GitHub Advanced Security features (including Dependency Review and CodeQL) are available free of charge.

### Architectural Solution
Rather than allowing the workflow to fail silently or crash the CI pipeline when GHAS is not enabled:
1. `github-dependency-review` executes with `continue-on-error: true` and logs diagnostic notices clarifying plan status. If GHAS is activated, it immediately functions with zero workflow modifications.
2. `dependency-vulnerability-audit` runs unconditionally on the GitHub-hosted Ubuntu runner, independently fetching advisory data from Google OSV and PyPA APIs without requiring any GHAS licenses.
3. PR merges remain strictly gated by the outcome of `dependency-vulnerability-audit`.

---

## 6. Verification & Test Evidence

### Baseline Security Status
- **Backend Tests**: 101/101 tests passed (`100% green`).
- **Modernized JWT Engine**: Upgraded from unmaintained `python-jose` to active, audited `pyjwt[crypto]>=2.9.0` and `cryptography>=43.0.0`, eliminating obsolete library CVEs (`GHSA-3qf3-8w2g-rqmx`, `GHSA-6c5p-j8vq-pqhj`).
- **Frontend Vulnerabilities**: `npm audit` reported **0 vulnerabilities** across 98 MIT, 5 Apache-2.0, 3 ISC, 2 BSD, and 2 MPL packages.
- **Controlled Test Fixtures**: Validated that deliberate injection of obsolete dependencies (e.g., `urllib3==1.26.4`) is immediately intercepted with 22 vulnerability alerts by the OSV scanning engine.

---

## 7. Operational Guidelines for Developers

1. **Adding a New Dependency**:
   - For backend: Add the package to `backend/pyproject.toml` and synchronize `backend/requirements.txt`.
   - For frontend: Run `npm install <package>` in `frontend/` to update both `package.json` and `package-lock.json`.
2. **Reviewing CI Check Failures**:
   - If Check 7 fails, open the **Dependency Vulnerability & License Audit** job log to see the affected package, version, CVE/GHSA identifier, and remediation recommendation.
   - Update the package to a patched version or choose an alternative dependency with an approved permissive license.
