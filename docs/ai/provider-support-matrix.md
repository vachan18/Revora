# REVORA — AI Provider Support Matrix

## Overview
This document establishes the verified operational support matrix for AI models and inference providers integrated into REVORA's Review Engine as of Cycle 4.

Every supported provider implements the abstract `BaseAIProvider` contract (`backend/app/review_engine/providers/base.py`), exposes health-check validation (`check_health()`), supports structured JSON response enforcement (`json_mode=True`), and is backed by contract and integration tests.

---

## 1. Provider Compatibility Matrix

| Provider Identifier | Primary Models Supported | Protocol / Transport | Authentication Mechanism | Streaming / SSE | JSON Mode Support | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`gemini`** | `gemini-1.5-pro`, `gemini-2.0-flash` | REST / HTTP/2 (`httpx`) | `GEMINI_API_KEY` (Query/Header) | Native SSE | Structured JSON Schema | `Production Ready` |
| **`anthropic`** | `claude-3-5-sonnet-20241022`, `claude-3-haiku` | Messages API (`httpx`) | `x-api-key` + version header | Native SSE | JSON System Prompt Enforcement | `Production Ready` |
| **`openai`** | `gpt-4o`, `gpt-4o-mini`, `o1-mini` | Chat Completions (`httpx`) | `Bearer OPENAI_API_KEY` | Native SSE | `json_object` Response Format | `Production Ready` |
| **`groq`** | `llama-3.3-70b-versatile`, `mixtral-8x7b-32768`| OpenAI-compatible (`httpx`) | `Bearer GROQ_API_KEY` | Native SSE | `json_object` Response Format | `Production Ready` |
| **`ollama`** | `llama3`, `codellama`, `deepseek-coder` | Local Daemon REST API | None / Optional Header | Native HTTP | `format: "json"` | `Production Ready (Self-Hosted)` |
| **`mock`** | `mock-v1` | In-Memory Deterministic Stub | None | Simulated Streams | Deterministic Structured Findings | `Testing / CI Only` |

---

## 2. Dynamic Failover & Circuit Breaker Architecture (Issue #58)

To eliminate single-provider outages and HTTP 429 rate limit disruptions, REVORA coordinates providers via `FailoverProviderRouter` and `CircuitBreaker`:

```mermaid
flowchart TD
    Req[PR Review Job] --> CB{Primary Provider\nCircuit Closed?}
    CB -->|Yes| Primary[Attempt Primary\ne.g. Gemini]
    CB -->|No / Tripped| Secondary[Attempt Secondary\ne.g. Anthropic]
    
    Primary -->|200 OK| Done[Structured Review Findings]
    Primary -->|429 / 503 / Timeout| Trip[Record Failure in CircuitBreaker]
    Trip --> Failover[Failover to Secondary\ne.g. Anthropic / OpenAI]
    Failover -->|200 OK| FallbackDone[Annotated Review with Failover Metadata]
    Failover -->|Failure| MockFallback[Mock / Graceful Fallback]
```

- **Failure Threshold**: 3 consecutive HTTP 429, 500, 503, or connection timeouts trip the circuit breaker from `CLOSED` to `OPEN`.
- **Cooldown Interval**: 300 seconds (5 minutes) in `OPEN` state before transitioning to `HALF_OPEN` for a trial probe request.
- **Failover Metadata**: All reviews record `provider_used`, `fallback_occurred`, and `fallback_chain` in audit logs and GitHub review summaries.

---

## 3. Configuration & Secrets Guidance
- Provider credentials must be set via environment variables or encrypted via AES-256 in the database (`settings/ai-providers`).
- Insecure development fallback keys are rejected in UAT and PROD environments.
- API keys are automatically masked in log outputs (`sk-...1234`).
