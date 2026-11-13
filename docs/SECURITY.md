# REVORA — Security Architecture & Threat Model

## 1. Security Philosophy

REVORA processes source code from potentially untrusted contributors across public and private GitHub repositories. Therefore:
- **All code and PR data is treated as untrusted input.**
- **No untrusted code is ever compiled, executed, or interpreted on the application host.**
- **Strict least-privilege policies are enforced across all components.**

---

## 2. Threat Analysis & Mitigations

| Threat | Risk Impact | REVORA Mitigation |
|---|---|---|
| **Forged Webhook Payloads** | Unauthorized review triggers, resource exhaustion, false reporting | All inbound webhook requests are authenticated using HMAC-SHA256 signature verification (`X-Hub-Signature-256`) with a shared secret before JSON parsing. |
| **Replay Attacks** | Duplicate runs, database bloat | Idempotency tracking based on unique `X-GitHub-Delivery` ID headers stored in `webhook_events`. |
| **Prompt Injection via PR Content** | Manipulation of LLM output, model exfiltration | PR titles, descriptions, and code hunks are isolated inside structured delimiters. System instructions enforce strict JSON outputs with schema validation. |
| **Secret Leaking in Prompts** | Exposure of secrets contained in PRs to third-party AI APIs | Static secret scanner runs *prior* to LLM calls; detected tokens/credentials in diffs are masked before dispatching context to the LLM. |
| **Arbitrary Code Execution** | Server compromise | The backend only performs lexical analysis, regex scanning, AST parsing with safe parsers, and text diff processing. No user-supplied scripts or commands are ever executed. |
| **Credential & API Key Theft** | Repository data compromise | GitHub App private keys and API tokens are loaded exclusively via environment variables or encrypted secrets vaults. Never logged or exposed. |
| **Malicious Output / False Positives** | Developer disruption, PR rejection | Line bounds verification guarantees that suggested comments only apply to lines actually present in the PR diff. Low-confidence findings (< 0.75) are withheld. |

---

## 3. Webhook Authentication Protocol

Each inbound GitHub webhook event is validated against the following algorithm:

```python
import hmac
import hashlib

def verify_github_signature(payload_body: bytes, secret: str, signature_header: str) -> bool:
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected_hash = hmac.new(
        key=secret.encode("utf-8"),
        msg=payload_body,
        digestmod=hashlib.sha256
    ).hexdigest()
    received_hash = signature_header.replace("sha256=", "")
    return hmac.compare_digest(expected_hash, received_hash)
```

Timing attacks are mitigated by using `hmac.compare_digest`.
