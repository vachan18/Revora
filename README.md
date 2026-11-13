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

</div>

---

## 1. Overview

**REVORA** is an enterprise-grade, extensible, AI-driven GitHub Pull Request (PR) code review and security intelligence platform. It analyzes pull requests in real-time, identifies security vulnerabilities (OWASP, CWE, secret leaks), performance regressions, architectural anti-patterns, and code smells, providing evidence-backed, line-accurate review feedback.

---

## 2. Review Workflow & Architecture

<div align="center">

![REVORA Architecture & Review Workflow](./assets/architecture-workflow.jpg)

</div>

### How It Works:
1. **GitHub PR Created or Updated:** Pull request webhook triggers REVORA's ingestion service with cryptographic HMAC-SHA256 verification.
2. **Deterministic Pre-flight Checks:** Fast static analysis and AST / regex rule gates catch obvious bugs, secret leaks, and security flaws immediately.
3. **AI Review Engine:** Diff hunks and relevant context are processed through structured LLM evaluation with strict anti-hallucination guardrails.
4. **Line-Accurate Review Publishing:** Evidence-backed comments with remediation code snippets are posted directly onto the GitHub PR diff.

---

## 3. Core Pillars & Design Principles

1. **Evidence-Backed Analysis**: No hallucinations or vague advice. Every finding cites exact lines, diff context, severity rating, and remediation code.
2. **Security-First Architecture**:
   - Repository code and PR diffs are treated as untrusted inputs.
   - Cryptographic HMAC-SHA256 signature verification for all GitHub webhooks.
   - Strict redacting of credentials and API keys prior to AI prompt construction.
   - Deterministic AST / regex rule gates prior to LLM evaluation.
3. **Modular Monorepo Structure**:
   - `backend/`: FastAPI REST API, asynchronous worker orchestration, PostgreSQL persistence via SQLAlchemy / Alembic.
   - `frontend/`: React 19 + TypeScript + Vite, Tailwind CSS, electric violet & midnight theme.
   - `review_engine/`: Diff parser, multi-stage static analysis pipeline, LLM review orchestrator.
   - `docs/`: In-depth architecture specifications, security threat models, and API schemas.
4. **Issue-Driven Development**: Work is executed strictly across defined phases tracked with verified acceptance criteria.

---

## 4. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS, Lucide Icons, React Router 7 |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, Uvicorn, Celery |
| **Persistence** | PostgreSQL (Production/Dev), SQLite (Local/Test mock-free), SQLAlchemy 2.0 Async, Alembic |
| **Review Engine** | Custom Unified Diff Parser, Heuristic Rule Engine, Static Analysis, Multi-LLM Orchestrator |
| **Integration** | GitHub App (REST & Webhooks with HMAC-SHA256) |
| **Testing** | `pytest`, `pytest-asyncio`, `httpx` (100% passing test suite) |

---

## 5. Project Directory Layout

```
revora/
├── assets/                  # Brand banners, architecture diagrams & visual media
├── .github/
│   ├── ISSUE_TEMPLATE/
│   └── workflows/           # CI/CD automated lint & test pipelines
├── backend/
│   ├── app/
│   │   ├── api/             # REST route routers (v1: Auth, Users, Repos, PRs, Reviews, Findings, Settings, Analytics)
│   │   ├── core/            # Config, security, database session, logging, rate limiter
│   │   ├── models/          # SQLAlchemy ORM models (12 domain models)
│   │   ├── schemas/         # Pydantic validation & serialization contracts
│   │   ├── services/        # Business logic & GitHub client
│   │   ├── repositories/    # Async data access layer
│   │   ├── workers/         # Celery background workers
│   │   ├── review_engine/   # Diff parser & review engine scaffolding
│   │   └── main.py          # Application entrypoint & Swagger /docs
│   ├── alembic/             # Database migrations
│   ├── tests/               # Backend automated test suite (14 passing tests)
│   └── pyproject.toml       # Python package dependencies & tools
├── frontend/
│   ├── src/
│   │   ├── components/      # UI components (DiffViewer, FindingCard, AppLayout, etc.)
│   │   ├── pages/           # Dashboard, PR Review Workspace, Analytics, Settings
│   │   ├── router.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── vite.config.ts
├── docs/
│   ├── ARCHITECTURE.md      # Detailed system architecture
│   ├── SECURITY.md          # Security policy, threat model & validation
│   ├── ROADMAP.md           # Implementation phase tracking
│   └── ISSUES.md            # Active issue registry & acceptance criteria
└── README.md
```

---

## 6. Development Phases & Progress

- [x] **Phase 0**: Project Initiation, Architecture Blueprint & Repository Setup
- [x] **Phase 1**: Frontend Foundation (React 19 + TypeScript + Vite, Electric Violet / Midnight UI, Diff Viewer)
- [x] **Phase 2**: Backend & Database Engineering (FastAPI, 12 SQLAlchemy ORM Models, Alembic Migrations, 14 Tests, OpenAPI Docs)
- [ ] **Phase 3**: Diff Parsing, Static Rules & AI Review Engine
- [ ] **Phase 4**: GitHub Webhook Ingestion & App Integration Layer
- [ ] **Phase 5**: End-to-End Review Pipeline, Automated Verification & Security Hardening
