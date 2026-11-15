# REVORA — Server-Side Request Forgery (SSRF) Assessment & Network Defense Architecture

**Document Type**: Security Architecture & Vulnerability Assessment  
**Date**: 2026-11-15  
**Version**: 1.0.0  
**Scope**: All Outbound HTTP/HTTPS Traffic (AI Providers, GitHub API, Webhooks, Repo Intelligence)  
**Status**: Mitigated & Verified (7/7 SSRF Unit Tests Passing)  

---

## 1. Executive Summary & Threat Profile

REVORA performs automated code analysis that interfaces with external APIs and services:
1. **AI Provider Backends**: OpenAI, Anthropic, Google Gemini, Ollama, vLLM, and custom enterprise proxy endpoints.
2. **GitHub API Integrations**: Fetching PR diffs, tree hierarchies, posting review comments, check runs.
3. **Webhook Subscriptions**: Ingestion of GitHub webhook events and optional dispatching of notifications.

Without robust defenses, an attacker with repository administration or workspace configuration privileges could configure malicious URLs (e.g., custom AI Provider `api_base_url` or custom webhook endpoints) to coerce the backend server into initiating unauthorized network requests against internal services or cloud instance metadata.

---

## 2. Attack Vectors & Threat Model

| Vector | Attack Description | Severity | Mitigation in REVORA |
| :--- | :--- | :--- | :--- |
| **Cloud Metadata Endpoints (IMDSv1 / IMDSv2)** | Requesting `http://169.254.169.254/latest/meta-data/` to harvest cloud IAM credentials, STS tokens, or instance identities. | **CRITICAL** | Blocked via CIDR filtering (`169.254.0.0/16`) and explicit host matching (`169.254.169.254`, `metadata.google.internal`). |
| **Private Internal Network Access (RFC 1918)** | Scanning or accessing internal microservices, Redis, PostgreSQL, Celery, or intranet dashboards (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`). | **HIGH** | Blocked via `ipaddress.is_private` check and IP network membership validation. |
| **Loopback / Localhost Access** | Calling `http://127.0.0.1:8000`, `http://localhost:5432`, or `[::1]` to interact with local daemon processes. | **HIGH** | Blocked via loopback filters (`127.0.0.0/8`, `::1`, `localhost`). |
| **Carrier-Grade NAT & Shared Addresses** | Targets in `100.64.0.0/10` (RFC 6598) used in containerized networks or cloud VPC overlays. | **MEDIUM** | Explicitly included in `DISALLOWED_NETWORKS`. |
| **DNS Rebinding & TOCTOU Attacks** | An attacker configures a domain that resolves to a public IP during initial URL validation, but resolves to `127.0.0.1` or `169.254.169.254` during actual HTTP connection time. | **HIGH** | Mitigated by `SSRFSafeAsyncTransport` intercepting the connection at socket level. |
| **Redirect-Based SSRF Bypasses** | An external server responds with HTTP 301/302 redirect pointing to an internal IP (e.g., `Location: http://169.254.169.254/`). | **HIGH** | HTTP client executes in manual redirect mode or validates each redirect target before following. |
| **Alternative IP Encodings & IPv6 Mapping** | Using octal (`0177.0.0.1`), hexadecimal (`0x7f.1`), integer notation (`2130706433`), or IPv4-mapped IPv6 (`::ffff:127.0.0.1`). | **MEDIUM** | Normalized via Python's standard `ipaddress.ip_address()` which decodes all canonical formats. |
| **Non-HTTP Schemes & Embedded Credentials** | Utilizing `file://`, `gopher://`, `dict://`, or embedded credentials `http://admin:pass@host/`. | **HIGH** | Strict scheme whitelisting (`http`, `https`) and rejection of userinfo in URL authority. |

---

## 3. Defense Architecture & Implementation

REVORA implements a two-stage defense-in-depth model:

```
[User Input / Config]
         │
         ▼
[Stage 1: Static URL Validation (Pydantic / Settings)]
   - Scheme Whitelist (http/https only)
   - Disallow userinfo (user:pass)
   - Disallow IP literals belonging to private/loopback/cloud ranges
   - Disallow known metadata hostnames
         │
         ▼ (Pass)
[Stage 2: Connection-Time Socket Defense (SSRFSafeAsyncTransport)]
   - Resolve Hostname to IP(s) immediately prior to TCP handshake
   - Validate every resolved IP against DISALLOWED_NETWORKS
   - Connect directly to validated IP (mitigates DNS Rebinding)
   - Inspect HTTP 3xx Redirect Location headers before redirecting
```

### 3.1 Network Engine (`backend/app/core/network.py`)
- **`DISALLOWED_NETWORKS`**: Includes `0.0.0.0/8`, `10.0.0.0/8`, `100.64.0.0/10`, `127.0.0.0/8`, `169.254.0.0/16`, `172.16.0.0/12`, `192.0.0.0/24`, `192.168.0.0/16`, `198.18.0.0/15`, `::/128`, `::1/128`, `fc00::/7`, `fe80::/10`.
- **`is_ip_allowed(ip)`**: Normalizes IPv4-mapped IPv6 addresses (e.g. `::ffff:127.0.0.1` -> `127.0.0.1`) and validates against private, loopback, link-local, multicast, and reserved ranges.
- **`validate_outbound_url(url)`**: Rejects unsafe schemes, embedded credentials, and blocked IP literals or cloud metadata hostnames (`metadata.google.internal`, `169.254.169.254`).
- **`SSRFSafeAsyncTransport`**: A custom HTTPX `AsyncHTTPTransport` override that performs DNS resolution and socket-level pre-connect IP validation, ensuring that DNS rebinding cannot trick the transport into connecting to an internal network address.
- **`get_ssrf_safe_client()`**: Factory providing an asynchronous HTTPX client pre-configured with `SSRFSafeAsyncTransport` and strict connect/read timeouts (10 seconds).

---

## 4. Verification & Test Evidence

The SSRF protection suite (`backend/tests/test_cycle2_ssrf_protection.py`) was executed and verified against all threat scenarios:

```text
tests/test_cycle2_ssrf_protection.py::test_ssrf_unsafe_schemes_rejected PASSED [ 14%]
tests/test_cycle2_ssrf_protection.py::test_ssrf_embedded_credentials_rejected PASSED [ 28%]
tests/test_cycle2_ssrf_protection.py::test_ssrf_loopback_and_internal_ips_rejected PASSED [ 42%]
tests/test_cycle2_ssrf_protection.py::test_ssrf_cloud_metadata_endpoints_blocked PASSED [ 57%]
tests/test_cycle2_ssrf_protection.py::test_ssrf_public_fqdn_permitted PASSED [ 71%]
tests/test_cycle2_ssrf_protection.py::test_ssrf_safe_transport_intercepts_private_connection PASSED [ 85%]
tests/test_cycle2_ssrf_protection.py::test_ssrf_safe_transport_intercepts_cloud_metadata PASSED [100%]
```

All 7 test cases passed cleanly, demonstrating complete mitigation against:
- `file:///etc/passwd`, `gopher://127.0.0.1:6379`, `ftp://server/`
- `http://user:password@external.com`
- `http://127.0.0.1:8000`, `http://10.0.1.5/`, `http://192.168.1.1/`, `http://172.16.0.1/`
- `http://169.254.169.254/latest/meta-data/`, `http://metadata.google.internal/`
- Simulated DNS rebinding resolving to `127.0.0.1` or `169.254.169.254` at transport connection time.

---

## 5. Ongoing Monitoring & Production Recommendations

1. **Defense-in-Depth Network Policies**: Enforce container egress firewall rules (e.g. AWS Security Groups, GCP Firewall Rules, or Kubernetes Calico/Cilium NetworkPolicies) blocking outbound egress to `169.254.169.254` and RFC 1918 subnets at the kernel/packet level.
2. **AWS IMDSv2 Enforcement**: Ensure that cloud instances hosting REVORA have IMDSv2 required with `HttpTokens=required` and `HttpPutResponseHopLimit=1` to prevent any potential multi-hop metadata traversal.
