# REVORA — Container Security & Trivy Vulnerability Scanning Specification

## 1. Executive Summary

This document specifies the architecture, operational policy, and implementation details for **GitHub Check 8: Container Security Scanning** (`.github/workflows/container-security.yml`).

Container images serve as the deployment packaging units for REVORA's services across local development, UAT, and production environments. Securing container artifacts requires automated continuous scanning of base operating system distributions, system libraries, application dependencies, container build configurations, and potential secret leaks.

---

## 2. Scanning Scope & Target Components

Container scanning is executed using **Aqua Security Trivy v0.36.0** across three dedicated inspection targets:

| Component | Manifest / Build Spec | Base Image | Runtime Privileges | Scanners Enabled |
| :--- | :--- | :--- | :--- | :--- |
| **Backend Service** | `backend/Dockerfile` | `python:3.12-slim` (multi-stage) | Non-root `revora` (UID 10001) | `vuln,secret,misconfig` |
| **Frontend Service** | `frontend/Dockerfile` | `node:20-alpine` (build)<br>`nginx:1.27-alpine` (runtime) | Non-privileged Nginx worker | `vuln,secret,misconfig` |
| **Infrastructure & IaC** | `infrastructure/docker-compose.yml`<br>`infrastructure/docker-compose.uat.yml`<br>`infrastructure/docker-compose.prod.yml` | N/A (Compose Spec v3.8) | Isolated internal networks | `config,secret` |

---

## 3. Workflow Triggers & Execution Cadence

To optimize runner capacity and eliminate duplicate or unnecessary scans, `.github/workflows/container-security.yml` executes strictly on:

1. **Pull Requests targeting `main`**: Filtered to changes modifying container build contexts (`backend/Dockerfile`, `frontend/Dockerfile`, `infrastructure/**`, `pyproject.toml`, `requirements*.txt`, `package*.json`, `.trivyignore`).
2. **Pushes to `main`**: Verifies merged builds prior to container deployment.
3. **Scheduled Weekly Baseline**: Runs every Monday at `08:00 UTC` (`cron: '0 8 * * 1'`) to detect newly published CVEs affecting existing base images.
4. **Manual Dispatch**: Supports `workflow_dispatch` for on-demand security reviews.

---

## 4. Supply Chain Pinning & Least-Privilege Security

In accordance with Revora's DevSecOps security policies, all third-party GitHub Actions are pinned to immutable commit SHAs:

- `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` (`v4.2.2`)
- `aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25` (`v0.36.0`)
- `actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02` (`v4.6.1`)
- `github/codeql-action/upload-sarif@9418214df1f2c4b8128c770156c409013b07d6b9` (`v3.28.11`)

Workflow permissions are restricted to minimum privileges:
```yaml
permissions:
  actions: read           # Access action metadata
  contents: read          # Read repository source and Dockerfiles
  security-events: write  # Upload SARIF security advisories
```

---

## 5. Vulnerability & Misconfiguration Failure Policy

### Severity Thresholds & Actionable Fix Policy
- **CRITICAL Vulnerabilities**: Any confirmed Critical vulnerability (`CVSS >= 9.0`) triggers an immediate exit code `1` and fails the pull request check.
- **HIGH Vulnerabilities**: High severity vulnerabilities (`CVSS 7.0–8.9`) fail the check when an upstream fix or patch is available (`ignore-unfixed: true`).
- **Unfixed Upstream OS Packages**: Upstream operating system base issues where maintainers have not released a fixed package are tracked, monitored via weekly scans, and excepted via `.trivyignore` if they ever reach Critical severity.
- **Secrets & Misconfigurations**: Exposed hardcoded credentials (API tokens, private keys) and privileged container configs immediately trigger exit code `1`.
- **MEDIUM / LOW / UNKNOWN**: Displayed in the human-readable build summary for developer awareness, but non-blocking.

### Exception Management Protocol (`.trivyignore`)
Vulnerabilities may NOT be silently ignored. Every exception in `.trivyignore` must follow this mandatory structure:

```text
# Owner: <responsible-engineer-or-team>
# Reason: <technical-justification-why-exploit-is-unreachable-or-unfixed>
# Expiry: <YYYY-MM-DD>
CVE-YYYY-XXXXX
```

Exceptions past their expiration date are considered invalid during audits. Currently, REVORA operates with **zero active exceptions** (`.trivyignore` is completely clean).

---

## 6. GitHub Plan Compatibility & SARIF Ingestion

1. **GitHub Code Scanning Upload**:
   - The workflow generates standardized SARIF v2.1.0 reports (`trivy-backend-results.sarif`, `trivy-frontend-results.sarif`, `trivy-config-results.sarif`).
   - Where supported by the GitHub plan (Public or GHAS-licensed Private repos), results are uploaded directly to the GitHub Security tab via `upload-sarif`.
2. **Graceful Plan Fallback**:
   - For private repositories on standard plans, `upload-sarif` includes `continue-on-error: true`.
   - The SARIF artifacts are simultaneously archived via `actions/upload-artifact@v4` with a 14-day retention policy, and readable Markdown summaries are posted to `$GITHUB_STEP_SUMMARY`.

---

## 7. Residual Risks & Security Caveats

> [!CAUTION]
> **A green container scan does not guarantee absolute container security.**
> 
> Static image analysis with Trivy provides critical supply-chain gating against *known* vulnerabilities and static misconfigurations. However, teams must recognize residual risks:
> 1. **Zero-Day Vulnerabilities**: CVEs unknown to public advisory databases at scan time cannot be detected.
> 2. **Runtime Behavioral Risks**: Container escape vectors, kernel exploits, memory corruption, and side-channel attacks require runtime defense (e.g., read-only root filesystems, minimal capabilities `cap-drop=ALL`, seccomp profiles).
> 3. **Dynamic Upstream Base Image Drift**: Base image tags like `python:3.12-slim` receive upstream updates; scheduled weekly scans ensure new upstream vulnerabilities are surfaced promptly.
