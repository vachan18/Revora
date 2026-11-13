# REVORA

> **AI that reviews. Intelligence that protects.**  
> *Category:* AI-powered GitHub Pull Request Review Platform.

---

## 1. Overview

**REVORA** is an enterprise-grade, extensible, AI-driven GitHub Pull Request (PR) code review and security intelligence platform. It analyzes pull requests in real-time, identifies security vulnerabilities (OWASP, CWE, secret leaks), performance regressions, architectural anti-patterns, and code smells, providing evidence-backed, line-accurate review feedback.

---

## 2. Core Pillars & Design Principles

1. **Evidence-Backed Analysis**: No hallucinations or vague advice. Every finding cites exact lines, diff context, severity rating, and remediation code.
2. **Security-First Architecture**:
   - Repository code and PR diffs are treated as untrusted inputs.
   - Cryptographic HMAC-SHA256 signature verification for all GitHub webhooks.
   - Strict redacting of credentials and API keys prior to AI prompt construction.
   - Deterministic AST / regex rule gates prior to LLM evaluation.
3. **Modular Monorepo Structure**:
   - `backend/`: FastAPI REST API, asynchronous worker orchestration, PostgreSQL persistence via SQLAlchemy / Alembic.
   - `frontend/`: React + TypeScript + Vite, Tailwind CSS, electric violet / midnight theme.
   - `review_engine/`: Diff parser, multi-stage static analysis pipeline, LLM review orchestrator.
   - `docs/`: In-depth architecture specifications, security threat models, and API schemas.
4. **Issue-Driven Development**: Work is executed strictly across defined phases tracked with verified acceptance criteria.

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS, Lucide Icons |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, Uvicorn |
| **Persistence** | PostgreSQL (Production/Dev), SQLite (Test/Local Mock-free), SQLAlchemy Async, Alembic |
| **Review Engine** | Custom Unified Diff Parser, Heuristic Rule Engine, Static Analysis, LLM Engine (OpenAI / Anthropic / Gemini API clients) |
| **Integration** | GitHub App (REST & Webhooks with HMAC-SHA256) |
| **Testing** | `pytest`, `pytest-asyncio`, `httpx` |

---

## 4. Project Directory Layout

```
revora/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── feature_request.md
│   │   ├── bug_report.md
│   │   └── security_issue.md
│   └── workflows/
├── backend/
│   ├── app/
│   │   ├── api/             # FastAPI route routers (v1)
│   │   ├── core/            # Config, security, database session
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── schemas/         # Pydantic validation schemas
│   │   ├── services/        # Business logic & GitHub client
│   │   ├── review_engine/   # Static checks, diff parser & AI engine
│   │   └── main.py          # Application entrypoint
│   ├── alembic/             # Database migrations
│   ├── tests/               # Backend automated test suite
│   ├── pyproject.toml       # Python package dependencies & tools
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/      # UI components (DiffViewer, FindingCard, etc.)
│   │   ├── hooks/
│   │   ├── pages/           # Dashboard, PR Review Workspace, Settings
│   │   ├── services/        # API client
│   │   ├── types/           # TypeScript definitions
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── tailwind.config.ts
├── docs/
│   ├── ARCHITECTURE.md      # Detailed system architecture
│   ├── SECURITY.md          # Security policy, threat model & validation
│   ├── ROADMAP.md           # Implementation phase tracking
│   └── ISSUES.md            # Active issue registry & acceptance criteria
├── .gitignore
├── .env.example
└── README.md
```

---

## 5. Development Phases

- [x] **Phase 0**: Project Initiation, Architecture Blueprint & Repository Setup
- [ ] **Phase 1**: Core Data Models, Database Layer & Health APIs
- [ ] **Phase 2**: GitHub Webhook Ingestion & App Integration Layer
- [ ] **Phase 3**: Diff Parsing, Static Rules & AI Review Engine
- [ ] **Phase 4**: Developer Web Interface (Electric Violet & Midnight Palette)
- [ ] **Phase 5**: End-to-End Review Pipeline, Automated Verification & Security Hardening
