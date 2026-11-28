<div align="center">

![REVORA Banner](./assets/banner.jpg)

# REVORA
### AI that reviews. Intelligence that protects.

*Enterprise-grade AI-powered GitHub Pull Request Review, Security Intelligence & Notification Platform.*

[![CI](https://github.com/vachan18/Revora/actions/workflows/ci.yml/badge.svg)](https://github.com/vachan18/Revora/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com)
[![React 19](https://img.shields.io/badge/React-19-61DAFB.svg)](https://react.dev)
[![Vite 8](https://img.shields.io/badge/Vite-8-646CFF.svg)](https://vitejs.dev)
[![Node 26](https://img.shields.io/badge/Node-26_LTS-339933.svg)](https://nodejs.org/)
[![uv](https://img.shields.io/badge/deps-uv_lockfile-DE5FE9.svg)](https://docs.astral.sh/uv/)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind-v4-38BDF8.svg)](https://tailwindcss.com/)
[![Docker Ready](https://img.shields.io/badge/Docker-Ready-2496ED.svg)](https://www.docker.com/)
[![OWASP Hardened](https://img.shields.io/badge/OWASP-Hardened-green.svg)](./docs/security/security-audit-report.md)

</div>

---

## 1. Overview

**REVORA** is an enterprise-grade, extensible, AI-driven GitHub Pull Request (PR) code review and security intelligence platform. It analyzes pull requests in real-time, identifies security vulnerabilities (OWASP Top 10, CWE classifications, hardcoded secret exposure), performance regressions, architectural anti-patterns, and code quality issues, publishing evidence-backed, line-accurate review feedback directly to GitHub PRs.

REVORA pairs a high-performance **FastAPI asynchronous backend** with a **Mixpanel Modern React 19 frontend** ("Violet Orbit"), featuring:
- **Modular Multi-Model AI Engine**: Support for Google Gemini, OpenAI, Anthropic Claude, Groq, and local Ollama with agreement scoring and multi-model consensus.
- **Notification Intelligence Platform**: Persistent database storage, real-time Server-Sent Events (SSE) live delivery, viewport toast system with coalescing multiplier badges, interactive header popover, dedicated full-page Notification Center (`/notifications`), and pluggable email dispatch (SMTP/SES/Console/Mock).
- **Automated Fix & Unit Test Generation**: Line-level before-and-after fix proposals with human-in-the-loop review/apply gates, plus boundary and error-path test generation.
- **Repository Policy Inheritance**: Per-repository review configurations with organization-wide policy fallback, severity gating thresholds, and path exclusions.
- **Model Context Protocol (MCP)**: Embedded and standalone MCP servers exposing pull request review and security queries with token authentication and structured audit trails.
- **Durable Background Review Jobs**: Reviews run as database-backed jobs with atomic claiming, retries with backoff, dead-lettering, and idempotent GitHub publishing, so API/worker restarts never lose or duplicate feedback ([details](./docs/operations/durable-review-jobs.md)).
- **Hardened Security Architecture**: Strict OWASP BOLA/IDOR protection, HMAC-SHA256 webhook signature verification with replay timestamp validation, proxy-aware sliding-window rate limiting, and automated PII/secret redaction.

---

## 2. Review Workflow & Architecture

<div align="center">

![REVORA Architecture & Review Workflow](./assets/architecture-workflow.jpg)

</div>

### End-to-End Processing Flow:

```
GitHub Pull Request Event (Open, Synchronize, Re-open)
         │
         ▼
Webhook Ingestion & Verification (HMAC-SHA256, Replay Timestamp, Sliding Window Rate Limiting)
         │
         ▼
Deterministic Static Analysis (AST Analyzers, Regex Secrets, Bandit, Ruff, ESLint, Semgrep)
         │
         ▼
Multi-Model AI Review Engine (<untrusted_diff> Sanitization, Model Consensus, Confidence Scoring)
         │
         ├──► Line-Accurate GitHub PR Review Comments & Gate Status (PASSED / BLOCKED)
         │
         ├──► Notification Intelligence Platform Dispatcher
         │        ├── Real-Time Live Stream (SSE /api/v1/notifications/stream)
         │        ├── In-App Notification Center (/notifications) & Interactive Bell Popover
         │        ├── App-Wide Viewport Toasts (Critical security alerts & coalescing counters)
         │        └── Digest & Email Engine (SMTP / SES / Console / Mock)
         │
         └──► Developer Intelligence & Security Dashboard (Telemetry, CWEs, Audit Logs, MCP)
```

1. **Webhook Ingestion**: Pull request events trigger REVORA's ingestion service with constant-time HMAC-SHA256 signature verification and payload bounding.
2. **Deterministic Pre-flight Checks**: AST analyzers, regex vulnerability scanners, and credential scrubbers detect critical flaws and secret exposure before any external API is contacted.
3. **Multi-Model AI Review**: Diffs bounded by `<untrusted_diff>` sanitization boundaries are evaluated across configured LLM models with finding deduplication and agreement tracking.
4. **Line-Accurate GitHub Publishing**: Findings are mapped to exact diff positions, and inline suggestions and summary comments with severity indicators are published via the GitHub Pull Request Review API.
5. **Continuous Re-review Tracking**: Pushes to existing PRs trigger incremental diff analysis, detecting resolved vs. recurring issues without comment duplication.
6. **Notification Delivery & Observability**: Real-time events stream immediately to user sessions, while audit logs, analytics metrics, and policy histories are persisted with multi-tenant isolation.

---

## 3. Core Capabilities & Feature Matrix

| Capability | Feature Details | Status |
|---|---|:---:|
| **GitHub Automation** | Automatic review on PR open, re-review on push, inline comments, review summaries, rate limit retry & idempotency. | **✅ Production Ready** |
| **Security Hardening** | OWASP Top 10 mitigation, BOLA/IDOR tenant isolation, SSRF prevention, strict `extra="forbid"` Pydantic models, secure headers. | **✅ Production Ready** |
| **Notification Intelligence** | Centralized 24-event catalog, persistent storage, unread tracking, bulk archival, and user preference controls. | **✅ Production Ready** |
| **Real-Time Live Delivery** | Server-Sent Events (SSE) `/api/v1/notifications/stream` with heartbeats, auto-reconnect, and multi-tab sync. | **✅ Production Ready** |
| **Interactive UX & Toasts** | Header bell with unread badge, popover flyout, viewport toast system with badge coalescing (`x2`, `x3`), and `/notifications` center. | **✅ Production Ready** |
| **Rate Limiting** | Multi-tier sliding window counters: Authenticated tokens (300/min), Public IP (120/min), Auth (20/min), Webhook (180/min). | **✅ Production Ready** |
| **Multi-Model Intelligence** | Simultaneous multi-provider review (Gemini, OpenAI, Anthropic, Groq, Ollama), finding comparison, and agreement scoring. | **✅ Production Ready** |
| **Repository Intelligence** | Bounded context retrieval: dependency detection, coding convention extraction, and module relationship mapping. | **✅ Production Ready** |
| **Review Policy Inheritance** | Repository-level custom configurations with organizational default fallbacks and audit history tracking. | **✅ Production Ready** |
| **AI Fix Proposals** | Automated before-and-after fix generation with mandatory human approval gates before application. | **✅ Production Ready** |
| **AI Test Generation** | Test suggestions for changed functions, boundary values, error paths, and security-critical code blocks. | **✅ Production Ready** |
| **Model Context Protocol** | Standalone MCP server exposing review and repository query capabilities with token auth and audit logging. | **✅ Production Ready** |
| **Containerization** | Multi-stage Docker builds for backend and frontend with non-root security execution and SPA routing. | **✅ Production Ready** |
| **Durable Review Jobs** | Persistent job queue with atomic claim, lease recovery, retry/backoff, dead-letter state, and idempotent publication. | **✅ Production Ready** |
| **Health & Observability** | Liveness (`/health/live`) and readiness (`/health/ready`) probes, structured JSON logging, `X-Request-ID` correlation, plus opt-in Sentry error tracking and OpenTelemetry tracing. | **✅ Production Ready** |

---

## 4. Technology Stack

| Layer | Technologies | Description |
|---|---|---|
| **Frontend Framework** | React 19, TypeScript, Vite 8 | Ultra-fast SPA with route lazy-loading and bundle chunk budgeting (<450 kB). |
| **Marketing Site** | Astro 7, React islands | Static public homepage in `marketing/`, served separately from the product app. |
| **Styling & Design** | Tailwind CSS v4, Lucide Icons, Motion | Mixpanel Modern ("Violet Orbit"): Electric Violet (`#7C3AED`), full dual dark/light themes. |
| **Backend Framework** | Python 3.12+, FastAPI, Pydantic v2 | High-throughput asynchronous REST API, OpenAPI/Swagger interactive docs. |
| **Persistence & ORM** | SQLAlchemy 2.0 Async, Alembic | Async relational data mapping, connection pooling, and automatic startup migrations. |
| **Databases** | PostgreSQL 16 (UAT/Production), SQLite (Local Dev Quickstart), Redis 7 | Multi-tenant relational storage, cache layer, and distributed rate limiting. |
| **Background Processing** | Celery, Redis | Durable review job execution, email dispatch, stale-job recovery, and notification retention pruning. |
| **AI Engine & Providers** | Gemini, OpenAI, Claude, Groq, Ollama | Multi-provider orchestration, AST static analyzers, and prompt injection sandboxing. |
| **Dependency Management** | `uv` + committed `backend/uv.lock`, npm lockfiles | Reproducible installs: Docker, CI, and audits all use the frozen lockfile. `pyproject.toml` is the single Python source. |
| **Observability** | Structured JSON logging, Sentry (opt-in), OpenTelemetry (opt-in) | Set `SENTRY_DSN` to enable error tracking (no PII, request bodies, or cookies are sent). `X-Request-ID` is propagated on every response. |
| **Testing & Quality** | `pytest` + coverage, `vitest` + coverage, Playwright, `ruff` (`E,F,W,I,B,S,ASYNC,SIM`), `basedpyright`, `oxlint` | Coverage floors and a type-error baseline enforced in CI, plus CodeQL, dependency review, container scanning, and Dependabot. |

---

## 5. Quick Start Guide

**Prerequisites:** Docker (Option A), or Python 3.12+ with [`uv`](https://docs.astral.sh/uv/) and Node.js 26 LTS (Option B; see `.nvmrc`).

### Option A: Local Containerized Stack (Docker Compose)

Spin up the entire application stack (PostgreSQL, Redis, Backend, and Frontend) with a single command:

```bash
# 1. Clone repository
git clone https://github.com/vachan18/Revora.git
cd Revora

# 2. Configure environment
cp .env.example .env

# 3. Start local stack
docker compose -f infrastructure/docker-compose.yml up --build -d

# 4. Access services
# Frontend Application: http://localhost:3000
# Marketing Site:        http://localhost:4321
# Backend API & Swagger: http://localhost:8000/docs
```

The stack runs PostgreSQL, Redis, the API, a Celery worker, the frontend, and the marketing site.

### Option B: Native Development Mode

#### 1. Backend Setup:
```bash
cd backend

# Install the exact locked dependencies (creates .venv automatically)
uv sync --frozen --extra dev

# Run database migrations (or let FastAPI auto-migrate on startup)
uv run alembic upgrade head

# Start development server (uses a local SQLite file unless DATABASE_URL is set)
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Add or upgrade a Python dependency by editing `backend/pyproject.toml`, then run `uv lock` and commit `backend/uv.lock`.

#### 2. Frontend Setup:
```bash
cd frontend

# Install dependencies
npm ci

# Start Vite development server
npm run dev -- --host 127.0.0.1 --port 5173
```

#### 3. Marketing Site (optional):
```bash
cd marketing
npm ci
npm run dev   # http://localhost:4321
```

- **Frontend Application**: `http://localhost:5173`
- **Backend API & Swagger**: `http://localhost:8000/docs`
- **First login**: no user is seeded. Open the app, choose **Sign up** to create an account, then sign in. (The sign-in form only prefills a placeholder email.)

---

## 6. Verification & Quality Gates

REVORA enforces a strict 100% green test policy across backend unit/integration suites, frontend components, type checks, and static security analyzers. CI runs all of these on every pull request:

```bash
# Backend tests with coverage (fails below the floor in pyproject.toml)
cd backend && uv run pytest --cov

# Backend lint: Ruff (includes bugbear, security, async and simplify rules)
cd backend && uv run ruff check app tests

# Backend type check: fails only on NEW errors (existing ones live in .basedpyright/baseline.json)
cd backend && uv run basedpyright

# Frontend lint, unit tests with coverage thresholds, and production build + bundle budget (<450 kB)
cd frontend && npm run lint && npm run test:coverage && npm run build

# Frontend end-to-end tests (Playwright)
cd frontend && npm run test:e2e
```

Coverage floors and the type baseline are ratchets: raise them as coverage improves and shrink the baseline as type errors are fixed. Never lower them to make a change pass.

---

## 7. Repository Layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI app (`app/`), Alembic migrations, Celery workers, pytest suite, `uv.lock` |
| `frontend/` | React 19 product application, Vitest unit tests, Playwright e2e tests |
| `marketing/` | Astro public homepage |
| `infrastructure/` | Docker Compose stacks (local, UAT, production), Nginx config, load tests |
| `docs/` | Architecture, security, deployment, and operations documentation |
| `.github/` | CI, CodeQL, container scanning, dependency review, and Dependabot configuration |

Useful docs: [Architecture](./docs/ARCHITECTURE.md), [Local setup](./docs/deployment/local-setup.md), [Environment variables](./docs/deployment/environment-variables.md), [Durable review jobs](./docs/operations/durable-review-jobs.md), and [GitHub App setup](./docs/GITHUB_APP_SETUP.md).

---

## 8. Security Architecture & Threat Defense

REVORA is architected from the ground up with defensive security principles aligned with OWASP guidelines:

- **BOLA / IDOR Tenant Isolation**: Every repository, pull request, review finding, and notification query enforces strict organization tenancy checks (`current_session.organization_id`). Unowned resources return uniform `404 Not Found` responses to prevent ID enumeration.
- **Secret & Token Redaction**: In-flight diffs and outgoing notifications are automatically scrubbed for credentials (GitHub PATs, OpenAI keys, AWS tokens, JWTs, Bearer headers) using high-entropy regex pattern detectors.
- **Prompt Injection Defense**: Diffs provided to LLMs are wrapped in structural delimiter tags (`<untrusted_diff>`) with instruction neutralizing pre-processors to mitigate prompt injection attacks.
- **Webhook Replay & Tamper Defense**: GitHub webhook payloads require constant-time HMAC-SHA256 signature verification (`X-Hub-Signature-256`), size bounding, and replay timestamp validation.
- **Distributed Sliding-Window Rate Limiting**: Redis-backed distributed rate limiters protect authentication, public endpoints, and webhook ingress against denial-of-service and brute-force attempts.
- **OWASP Recommended Security Headers**: Strict CSP, HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `X-XSS-Protection` headers enforced across all API responses.

---

## 9. Contributor Guidelines & Rules

All maintainers, contributors, and coding agents must follow [CLAUDE.md](./CLAUDE.md) as the canonical repository-wide engineering standard:

- **Human-Only Merge Rule**: Pull requests may only be merged manually by a human person. Automated tools, agents, and scripts must **never** run `gh pr merge`, call a merge API, or merge locally into `main`.
- **Developer Ticket & PR Assignment**: Every issue worked on and every pull request raised must be assigned to the developer/author (`vachan18` / `@me`).
- **Zero-Warning Linter Gate**: All code must pass `ruff check app tests` and `basedpyright` (Python, no new type errors) and `oxlint --deny-warnings` (TypeScript/React) with 0 warnings before PR creation.
- **Reproducible Dependencies**: Commit lockfile changes (`backend/uv.lock`, `package-lock.json`) together with the manifest change that caused them.

For more details on local contribution workflows, see [CONTRIBUTING.md](./CONTRIBUTING.md) and [AGENTS.md](./AGENTS.md).

---

## 10. License

This project is licensed under the MIT License — see the [LICENSE](./LICENSE) file for details.
