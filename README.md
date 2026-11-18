<div align="center">

![REVORA Banner](./assets/banner.jpg)

# REVORA
### AI that reviews. Intelligence that protects.

*Enterprise-grade AI-powered GitHub Pull Request Review & Security Intelligence Platform.*

[![CI](https://github.com/vachan18/revora/actions/workflows/ci.yml/badge.svg)](https://github.com/vachan18/revora/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com)
[![React 19](https://img.shields.io/badge/React-19-61DAFB.svg)](https://react.dev)
[![Vite 8](https://img.shields.io/badge/Vite-8-646CFF.svg)](https://vitejs.dev)
[![Docker Ready](https://img.shields.io/badge/Docker-Ready-2496ED.svg)](https://www.docker.com/)
[![OWASP Hardened](https://img.shields.io/badge/OWASP-Hardened-green.svg)](./docs/security/security-audit-report.md)

</div>

---

## 1. Overview

**REVORA** is an enterprise-grade, extensible, AI-driven GitHub Pull Request (PR) code review and security intelligence platform. It analyzes pull requests in real-time, identifies security vulnerabilities (OWASP Top 10, CWE, secret leaks), performance regressions, architectural anti-patterns, and code quality issues, publishing evidence-backed, line-accurate review feedback directly to GitHub PRs.

REVORA features a modular multi-model AI engine (supporting Gemini, OpenAI, Anthropic, Groq, and local Ollama), repository context intelligence, automated fix generation with mandatory human approval gates, automated unit test generation, Model Context Protocol (MCP) support, and production-grade containerization with zero-downtime health probes.

---

## 2. Review Workflow & Architecture

<div align="center">

![REVORA Architecture & Review Workflow](./assets/architecture-workflow.jpg)

</div>

### End-to-End Processing Flow:
1. **Webhook Ingestion**: Pull request events trigger REVORA's ingestion service with constant-time HMAC-SHA256 signature verification and sliding window rate limiting.
2. **Deterministic Pre-flight Checks**: AST analyzers, regex vulnerability scanners, and credential scrubbers detect critical flaws and secret exposure before any external API is contacted.
3. **Multi-Model AI Review**: Diffs bounded by `<untrusted_diff>` sanitization boundaries are evaluated across configured LLM models with finding deduplication and agreement tracking.
4. **Line-Accurate GitHub Publishing**: Findings are mapped to exact diff positions, and inline suggestions and summary comments with severity indicators are published via the GitHub Pull Request Review API.
5. **Continuous Re-review Tracking**: Pushes to existing PRs trigger incremental diff analysis, detecting resolved vs. recurring issues without comment duplication.
6. **Developer Dashboard & MCP**: Review outcomes, developer intelligence metrics, and audit logs are accessible via the React dashboard or through the Model Context Protocol (MCP) server.

---

## 3. Core Capabilities & Feature Matrix

| Capability | Feature Details | Status |
|---|---|:---:|
| **GitHub Automation** | Automatic review on PR open, re-review on push, inline comments, review summaries, rate limit retry & idempotency. | **✅ Verified** |
| **Security Hardening** | OWASP Top 10 mitigation, BOLA/IDOR tenant isolation, SSRF prevention, strict `extra="forbid"` Pydantic models, secure headers. | **✅ Verified** |
| **Rate Limiting** | Multi-tier sliding window counters: Authenticated tokens (300/min), Public IP (120/min), Auth (20/min), Webhook (180/min). | **✅ Verified** |
| **Multi-Model Intelligence**| Simultaneous multi-provider review (Gemini, OpenAI, Anthropic, Groq, Ollama), finding comparison, and agreement scoring. | **✅ Verified** |
| **Repository Intelligence** | Bounded context retrieval: dependency detection, coding convention extraction, and module relationship mapping. | **✅ Verified** |
| **AI Fix Proposals** | Automated before-and-after fix generation with mandatory human approval gates before application. | **✅ Verified** |
| **AI Test Generation** | Test suggestions for changed functions, boundary values, error paths, and security-critical code blocks. | **✅ Verified** |
| **Model Context Protocol** | Standalone MCP server exposing review and repository query capabilities with token auth and audit logging. | **✅ Verified** |
| **Containerization** | Multi-stage Docker builds for backend and frontend with non-root security execution and SPA routing. | **✅ Verified** |
| **Health Monitoring** | Liveness probe (`/health/live`), dependency readiness probe (`/health/ready`), structured JSON logging, and OpenTelemetry. | **✅ Verified** |

---

## 4. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS v4, Lucide Icons, React Router 7 |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, Uvicorn, SQLAlchemy 2.0 Async, Alembic, Celery, Redis |
| **Persistence** | PostgreSQL 16 (Local/UAT/Prod), SQLite (Async local quickstart), Redis 7 |
| **AI Review Engine** | Unified Diff Parser, AST Rule Visitors, Prompt Sanitization Sandbox, Multi-Provider Orchestrator |
| **Integration** | GitHub App (REST API & Webhooks with HMAC-SHA256 signature verification) |
| **Observability** | Structured JSON logging (`JsonLogFormatter`), OpenTelemetry hooks, Docker/K8s health probes |
| **Testing & Quality** | `pytest` (89 tests, 100% passing), `vitest` (100% passing), `ruff`, `oxlint` (0 errors) |

---

## 5. Repository Directory Layout

```
revora/
├── assets/                           # Banners, architectural diagrams & design assets
├── .github/
│   ├── ISSUE_TEMPLATE/               # Standardized GitHub issue templates
│   └── workflows/                    # GitHub Actions CI/CD pipelines
├── backend/
│   ├── app/
│   │   ├── api/                      # REST API endpoints (v1: auth, repos, prs, reviews, findings, mcp, health)
│   │   ├── core/                     # Configuration, database session, security, rate limiting, logging, telemetry
│   │   ├── models/                   # SQLAlchemy ORM models (12 domain models)
│   │   ├── schemas/                  # Strict Pydantic models (extra="forbid")
│   │   ├── services/                 # GitHub App service, review formatter, commit status reporter
│   │   ├── repositories/             # Async data access layer
│   │   ├── review_engine/            # AST analyzers, multi-model orchestrator, repo intelligence, fix/test generators
│   │   ├── mcp/                      # Model Context Protocol server tools, auth & audit logging
│   │   └── main.py                   # FastAPI entrypoint, middleware & security headers
│   ├── alembic/                      # Database migrations
│   ├── tests/                        # Automated test suite (89 passing tests across all modules)
│   ├── Dockerfile                    # Multi-stage production container build (Python 3.12-slim, non-root user)
│   └── pyproject.toml                # Dependencies, ruff, pytest configuration
├── frontend/
│   ├── src/
│   │   ├── components/               # UI components (DiffViewer, FindingCard, MetricCard, Layout)
│   │   ├── pages/                    # Dashboard, PR Review Detail, Analytics, Repositories, Settings
│   │   ├── services/                 # Typed API client
│   │   └── router.tsx                # Client-side routing
│   ├── Dockerfile                    # Multi-stage production container build (Node builder + Nginx runner)
│   ├── nginx.conf                    # SPA fallback, gzip compression, caching & security headers
│   └── package.json                  # Frontend dependencies & scripts
├── infrastructure/
│   ├── docker-compose.yml            # LOCAL environment multi-container stack (PostgreSQL, Redis, Backend, Frontend)
│   └── docker-compose.uat.yml        # UAT environment stack with isolated storage, credentials & networking
├── docs/
│   ├── deployment/                   # Local setup, UAT setup, environment variables, monitoring guide
│   ├── security/                     # Comprehensive OWASP & threat audit reports
│   └── quality-assurance/           # Phase reports, bug remediation logs, and verification evidence
├── .env.example                      # Master configuration template separating LOCAL and UAT
└── README.md                         # Project documentation
```

---

## 6. Implementation Milestones & Verification

| Phase | Milestone Name | Scope & Deliverables | Status |
|:---:|---|---|:---:|
| **Phase 0** | Repository Architecture | Monorepo structure, tooling configuration, CI workflows | **✅ Completed** |
| **Phase 1** | Frontend Foundation | React 19 + TypeScript + Vite, Electric Violet / Midnight UI, Diff Viewer | **✅ Completed** |
| **Phase 2** | Backend & Database | FastAPI, 12 SQLAlchemy ORM models, Alembic migrations, OpenAPI docs | **✅ Completed** |
| **Phase 3** | Diff & Static Engine | Unified diff parser, AST security scanners, heuristic rule engine | **✅ Completed** |
| **Phase 4** | GitHub Webhook Layer | HMAC-SHA256 signature verification, deduplication, event handlers | **✅ Completed** |
| **Phase 5** | AI Review Pipeline | Multi-stage LLM evaluation, finding validation, confidence thresholds | **✅ Completed** |
| **Phase 6** | PR Review Automation | Inline diff comments, review summaries, push re-review tracking | **✅ Completed** |
| **Phase 7** | Advanced Intelligence | Multi-model comparison, repo context, AI fix/test generation, MCP server | **✅ Completed** |
| **Phase 8** | System Audit & E2E | Full system testing, webhook-to-comment pipeline, bug remediation | **✅ Completed** |
| **Phase 9** | Security & UAT Readiness | OWASP hardening, rate limiting, BOLA/SSRF defense, Docker LOCAL & UAT stacks | **✅ Completed** |

---

## 7. Quick Start Guide

### Option A: Local Containerized Stack (Docker Compose)

The fastest way to spin up the entire application stack (PostgreSQL, Redis, Backend, and Frontend):

```bash
# 1. Clone repository
git clone https://github.com/vachan18/Revora.git
cd Revora

# 2. Configure environment
cp .env.example .env

# 3. Start local stack
docker compose -f infrastructure/docker-compose.yml up --build -d

# 4. Access services
# Frontend: http://localhost:3000
# Backend API & Swagger: http://localhost:8000/docs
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
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

#### 2. Frontend Setup:
```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## 8. Verification & Testing

REVORA enforces a strict 100% green-test gate across backend unit, integration, frontend, and static analysis:

```bash
# Run complete backend pytest suite (89 passing tests)
cd backend && python -m pytest tests

# Run security hardening suite (13 passing tests)
cd backend && python -m pytest tests/test_p9_security_hardening.py

# Run backend linter (0 errors)
cd backend && python -m ruff check .

# Run frontend tests & build
cd frontend && npm test
cd frontend && npm run build
cd frontend && npm run lint
```

---

## 9. Environment Architecture: LOCAL vs. UAT

In Phase 9, REVORA operates strictly across **two** active environments. Production is intentionally not deployed in this phase:

- **LOCAL (`ENVIRONMENT=development`)**: For local development and testing. Uses SQLite or local Docker Compose PostgreSQL, text logging, and live code reloading.
  - Setup Guide: [docs/deployment/local-setup.md](./docs/deployment/local-setup.md)
- **UAT (`ENVIRONMENT=uat`)**: Hosted staging environment for User Acceptance Testing. Uses isolated PostgreSQL and password-authenticated Redis, structured JSON logging, non-root containers, and health check orchestration.
  - Setup Guide: [docs/deployment/uat-setup.md](./docs/deployment/uat-setup.md)
- **Environment Reference**: [docs/deployment/environment-variables.md](./docs/deployment/environment-variables.md)
- **Security Audit**: [docs/security/security-audit-report.md](./docs/security/security-audit-report.md)
- **Observability Guide**: [docs/deployment/monitoring-and-troubleshooting.md](./docs/deployment/monitoring-and-troubleshooting.md)

---

## 10. Contributor Rules

All maintainers, contributors, reviewers, Copilot sessions, and coding agents must follow the canonical [CLAUDE.md](./CLAUDE.md) engineering and workflow rules. The [CONTRIBUTING.md](./CONTRIBUTING.md) guide summarizes the human contribution workflow, and [AGENTS.md](./AGENTS.md) plus [.github/copilot-instructions.md](./.github/copilot-instructions.md) provide tool-specific entry points.

Pull requests may only be merged manually by a human person. Automated tools must not merge pull requests or push directly to `main`.

---

## 11. License

This project is licensed under the MIT License — see the [LICENSE](./LICENSE) file for details.
