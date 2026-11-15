<div align="center">

![REVORA Banner](./assets/banner.jpg)

# REVORA
### AI that reviews. Intelligence that protects.

*Enterprise-grade AI-powered GitHub Pull Request Review & Security Intelligence Platform.*

[![CI](https://github.com/vachan18/Revora/actions/workflows/ci.yml/badge.svg)](https://github.com/vachan18/Revora/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com)
[![React 19](https://img.shields.io/badge/React-19-61DAFB.svg)](https://react.dev)
[![Vite 8](https://img.shields.io/badge/Vite-8-646CFF.svg)](https://vitejs.dev)
[![Tests Passing](https://img.shields.io/badge/Tests-160%20Passed-brightgreen.svg)](./backend/tests)
[![Playwright E2E](https://img.shields.io/badge/E2E-Playwright%20Tested-purple.svg)](./frontend/e2e)
[![Docker Ready](https://img.shields.io/badge/Docker-Production%20Ready-2496ED.svg)](./infrastructure)
[![OWASP Hardened](https://img.shields.io/badge/OWASP-Hardened-green.svg)](./docs/security/security-hardening-report.md)

</div>

---

## 1. Overview

**REVORA** is an enterprise-grade, extensible, AI-driven GitHub Pull Request (PR) code review and security intelligence platform. It analyzes pull requests in real-time, identifies security vulnerabilities (OWASP Top 10, CWE, credential exposure), performance regressions, architectural anti-patterns, and code quality issues, publishing evidence-backed, line-accurate review feedback directly to GitHub PRs.

REVORA features a modular multi-model AI engine (supporting Gemini, OpenAI, Anthropic, Groq, and local Ollama), repository context intelligence, multi-tenant organization workspaces, RBAC, sanitized immutable audit logging, automated fix proposals with mandatory human approval gates, developer intelligence analytics export (CSV, JSON, HTML Audit Reports), Playwright browser automation, and production-grade zero-downtime release automation.

---

## 2. Review Workflow & Architecture

<div align="center">

![REVORA Architecture & Review Workflow](./assets/architecture-workflow.jpg)

</div>

### End-to-End Processing Flow:
1. **Webhook Ingestion**: Pull request events trigger REVORA's ingestion service with constant-time HMAC-SHA256 signature verification, replay protection, and Redis-backed sliding window rate limiting.
2. **Deterministic Pre-flight Checks**: AST analyzers, regex vulnerability scanners, and credential scrubbers detect critical flaws and secret exposure before any external API is contacted.
3. **Multi-Model AI Review**: Diffs bounded by `<untrusted_diff>` sanitization boundaries are evaluated across configured LLM models with finding deduplication and agreement tracking.
4. **Line-Accurate GitHub Publishing**: Findings are mapped to exact diff positions, and inline suggestions and summary comments with severity indicators are published via the GitHub Pull Request Review API.
5. **Continuous Re-review Tracking**: Pushes to existing PRs trigger incremental diff analysis, detecting resolved vs. recurring issues without comment duplication.
6. **Developer Dashboard & MCP**: Review outcomes, developer intelligence metrics, sanitized audit logs, and analytics export engines are accessible via the React dashboard or through the Model Context Protocol (MCP) server.

---

## 3. Core Capabilities & Feature Matrix

| Capability | Feature Details | Status |
|---|---|:---:|
| **GitHub Automation** | Automatic review on PR open, re-review on push, inline comments, review summaries, rate limit retry & idempotency. | **✅ Verified** |
| **Security Hardening** | OWASP Top 10 mitigation, BOLA/IDOR tenant isolation, connection-time SSRF defense, strict `extra="forbid"` Pydantic models. | **✅ Verified** |
| **Shared Rate Limiting** | Shared Redis-backed rate limiting with seamless thread-safe in-memory fallback. Endpoints, IPs, and webhooks throttled. | **✅ Verified** |
| **Multi-Tenancy & RBAC** | Organization workspaces, token-based team invitations, role-based access control (`admin`, `maintainer`, `member`, `viewer`), last-admin guard. | **✅ Verified** |
| **Immutable Audit Trails** | Centralized audit service with automatic recursive secret sanitization redacting tokens, passwords, and API keys. | **✅ Verified** |
| **Analytics Export Engine** | Streaming RFC 4180 CSV, structured JSON, and styled printable executive HTML audit reports. | **✅ Verified** |
| **Multi-Model Intelligence**| Simultaneous multi-provider review (Gemini, OpenAI, Anthropic, Groq, Ollama), finding comparison, and agreement scoring. | **✅ Verified** |
| **Repository Intelligence** | Bounded context retrieval: dependency detection, coding convention extraction, and module relationship mapping. | **✅ Verified** |
| **AI Fix Proposals** | Automated before-and-after fix generation with mandatory human approval gates before application. | **✅ Verified** |
| **End-to-End Browser Tests** | Playwright test suite validating authentication, repositories, pull request reviews, and finding triage. | **✅ Verified** |
| **Load Benchmarked** | Stress-tested under 50 concurrent webhooks (23.3 req/s) and 200 concurrent read requests (1,147 req/s) with 0 errors. | **✅ Verified** |
| **Production Operations** | Automated nightly backups with SHA-256 checksums, non-disruptive scratch restoration tests, and migration rollback scripts. | **✅ Verified** |

---

## 4. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS v4, Lucide Icons, React Router 7, TanStack Query |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, Uvicorn, SQLAlchemy 2.0 Async, Alembic, Celery, Redis |
| **Persistence** | PostgreSQL 16 (Local/UAT/Prod), SQLite (Async local quickstart), Redis 7 |
| **AI Review Engine** | Unified Diff Parser, AST Rule Visitors, Prompt Sanitization Sandbox, Multi-Provider Orchestrator |
| **Integration** | GitHub App (REST API & Webhooks with HMAC-SHA256 signature verification) |
| **Observability** | Structured JSON logging (`JsonLogFormatter`), OpenTelemetry hooks, Docker/K8s health probes |
| **Testing & Quality** | `pytest` (160 tests, 100% passing), `vitest` (13 tests, 100% passing), Playwright E2E, `oxlint` (0 errors) |

---

## 5. Repository Directory Layout

```
revora/
├── assets/                           # Banners, architectural diagrams & design assets
├── .github/
│   ├── ISSUE_TEMPLATE/               # Standardized GitHub issue templates
│   └── workflows/                    # Automated CI/CD pipelines (Backend, Frontend, Security Scans, CodeQL)
├── backend/
│   ├── app/
│   │   ├── api/v1/                   # REST API endpoints (auth, repos, prs, reviews, findings, orgs, audit, analytics, mcp)
│   │   ├── core/                     # Config, database session, security, rate limiting, logging, telemetry, exceptions
│   │   ├── models/                   # SQLAlchemy ORM models (Organization, User, Repository, Review, Finding, AuditLog, etc.)
│   │   ├── schemas/                  # Strict Pydantic models (extra="forbid")
│   │   ├── services/                 # Organization, Audit, Export, Webhook, GitHub App, and Review services
│   │   ├── repositories/             # Async data access layer
│   │   ├── review_engine/            # AST analyzers, multi-model orchestrator, repo intelligence, fix/test generators
│   │   ├── mcp/                      # Model Context Protocol server tools, auth & audit logging
│   │   └── main.py                   # FastAPI entrypoint, middleware, security headers & lifespan
│   ├── alembic/                      # Database migrations
│   ├── tests/                        # Automated test suite (160 passing tests across all modules)
│   ├── Dockerfile                    # Multi-stage production container build (Python 3.12-slim, non-root user)
│   └── pyproject.toml                # Dependencies, ruff, pytest configuration
├── frontend/
│   ├── src/
│   │   ├── components/               # UI components (DiffViewer, FindingCard, MetricCard, Layout, Badges)
│   │   ├── pages/                    # Dashboard, Repositories, PR Detail, Analytics, Security, Settings, Organization
│   │   ├── services/                 # Centralized typed API client with authentication & real data integration
│   │   └── router.tsx                # Client-side routing
│   ├── e2e/                          # Playwright browser end-to-end automation test suite
│   ├── playwright.config.ts          # Playwright test configuration
│   ├── Dockerfile                    # Multi-stage production container build (Node builder + Nginx runner)
│   ├── nginx.conf                    # SPA fallback, gzip compression, caching & security headers
│   └── package.json                  # Frontend dependencies & scripts
├── infrastructure/
│   ├── docker-compose.yml            # Local development multi-container stack
│   ├── docker-compose.uat.yml        # UAT staging stack with isolated storage, credentials & networking
│   ├── docker-compose.prod.example.yml # Production enterprise deployment blueprint
│   ├── load-tests/                   # Locustfile & high-concurrency automated stress test runner
│   └── scripts/                      # backup-db.sh, backup-restore-test.sh, migration-rollback-test.sh
├── docs/
│   ├── ai/                           # AI provider support matrix, evaluation methodology & quality reports
│   ├── deployment/                   # Local/UAT/Prod deployment guides, release management, disaster recovery runbook
│   ├── frontend/                     # Frontend real-data integration audit report
│   ├── operations/                   # Backup & recovery architecture, monitoring & alerting rules
│   ├── product/                      # Organization hierarchy & RBAC permission matrix
│   ├── quality-assurance/           # Cycle reports (Cycle 1–5), load benchmark report, final readiness report
│   └── security/                     # Security hardening report, SSRF assessment, auth/authz audit
├── .env.example                      # Configuration template separating LOCAL, UAT, and PROD
└── README.md                         # Master project documentation
```

---

## 6. Engineering Development Cycles & Deliverables

| Cycle | Focus Area | Deliverables & Scope | Status |
|:---:|---|---|:---:|
| **Cycle 1** | Baseline Architecture & MVP Pipeline | Monorepo setup, database schemas, diff parser, webhook handler, basic AI review, GitHub inline comments. | **✅ Completed** |
| **Cycle 2** | Security & Reliability Hardening | Shared Redis rate limiting, credential removal, SSRF protection at connection-time, BOLA defense, replay protection. | **✅ Completed** |
| **Cycle 3** | Frontend & Real Data Integration | Removal of fixture fallbacks, real API wiring across all pages, centralized error handling, loading skeletons, responsive UI. | **✅ Completed** |
| **Cycle 4** | AI Review Intelligence & Accuracy | Multi-model evaluation dataset, provider support matrix (Gemini, OpenAI, Anthropic, Groq, Ollama), structured prompt sandbox. | **✅ Completed** |
| **Cycle 5** | Product Maturity & Release Readiness | Organization workspaces, RBAC, sanitized audit trails, analytics export (CSV/JSON/PDF), Playwright E2E suite, load stress benchmarks, zero-downtime release blueprint. | **✅ Completed** |

---

## 7. Quick Start Guide

### Option A: Local Containerized Stack (Docker Compose)

Spin up the entire application stack (PostgreSQL, Redis, Backend, and Frontend):

```bash
# 1. Clone repository
git clone https://github.com/vachan18/Revora.git
cd Revora

# 2. Configure environment
cp .env.example .env

# 3. Start local stack
docker compose -f infrastructure/docker-compose.yml up --build -d

# 4. Access services
# Frontend Web App: http://localhost:3000 (or http://localhost:5173)
# Backend API & Swagger Docs: http://localhost:8000/docs
```

### Option B: Native Development Mode

#### 1. Backend Setup:
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev,test]"

# Run database migrations
alembic upgrade head

# Start development server
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

#### 2. Frontend Setup:
```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## 8. Verification & Testing

REVORA enforces a strict 100% green-test gate across backend unit, integration, frontend, end-to-end, and static analysis:

```bash
# 1. Run complete backend pytest suite (160 passing tests)
cd backend && python -m pytest tests -v

# 2. Run frontend unit & integration tests (Vitest)
cd frontend && npm test

# 3. Run frontend linter & production build
cd frontend && npm run lint
cd frontend && npm run build

# 4. Run Playwright End-to-End browser tests
cd frontend && npm run test:e2e

# 5. Run UAT load benchmarking & stress testing
python infrastructure/load-tests/run_load_test.py
```

---

## 9. Release Promotion Architecture: DEV → UAT → PROD

REVORA operates under a controlled promotion lifecycle:

- **DEV (`ENVIRONMENT=development`)**: For local development and testing. Uses SQLite or local Docker PostgreSQL, text logging, and live code reloading.
  - Setup Guide: [docs/deployment/local-setup.md](./docs/deployment/local-setup.md)
- **UAT (`ENVIRONMENT=uat`)**: Hosted staging environment for User Acceptance Testing. Uses isolated PostgreSQL and password-authenticated Redis, structured JSON logging, non-root containers, and health check orchestration.
  - Setup Guide: [docs/deployment/uat-setup.md](./docs/deployment/uat-setup.md)
- **PROD (`ENVIRONMENT=production`)**: High-availability, zero-downtime multi-worker cluster with rolling releases and gated approvals.
  - Production Blueprint: [docs/deployment/production-deployment-guide.md](./docs/deployment/production-deployment-guide.md)
  - Release Management: [docs/deployment/release-management.md](./docs/deployment/release-management.md)
  - Disaster Recovery Runbook: [docs/deployment/disaster-recovery-runbook.md](./docs/deployment/disaster-recovery-runbook.md)
  - Final Readiness & Certification: [docs/quality-assurance/final-readiness-report.md](./docs/quality-assurance/final-readiness-report.md)

---

## 10. License

This project is licensed under the MIT License — see the [LICENSE](./LICENSE) file for details.
