# REVORA — Active Issue Registry & GitHub Project Tracker

This document tracks all formal project issues, feature tasks, bug fixes, and security enhancements in accordance with GitHub issue-driven development rules.

| Issue ID | Type | Title | Phase | Status | Branch | Assignee |
|---|---|---|---|---|---|---|
| **#1** | Chore | Project Initiation, Architecture Blueprint & Specs | Phase 0 | **Completed** | `main` | Lead Architect |
| **#2** | Feature | Backend Foundation, Configuration & Database Engine | Phase 1 | **Pending Approval** | `feature/issue-2-backend-foundation` | Backend Engineer |
| **#3** | Feature | Domain ORM Models & Alembic Migration Schema | Phase 1 | **Pending Approval** | `feature/issue-3-domain-models` | Backend Engineer |
| **#4** | Feature | REST API Schemas, Endpoints & Health Route | Phase 1 | **Pending Approval** | `feature/issue-4-api-endpoints` | Full-Stack Engineer |
| **#5** | Test | Automated Backend Unit & Integration Test Suite | Phase 1 | **Pending Approval** | `feature/issue-5-backend-tests` | DevOps / Test Engineer |
| **#6** | Security | GitHub Webhook Ingestion & HMAC-SHA256 Auth | Phase 2 | **Queued** | `feature/issue-6-webhook-auth` | Security Engineer |
| **#7** | Feature | GitHub REST & GraphQL API Client Service | Phase 2 | **Queued** | `feature/issue-7-github-client` | Backend Engineer |
| **#8** | Feature | Unified Diff Parser & Chunker | Phase 3 | **Queued** | `feature/issue-8-diff-parser` | AI / Core Engineer |
| **#9** | Security | Static Secret & Dangerous Sink Heuristics Engine | Phase 3 | **Queued** | `feature/issue-9-static-scanner` | Security Engineer |
| **#10** | Feature | AI Review Engine Orchestrator & Guardrails | Phase 3 | **Queued** | `feature/issue-10-ai-engine` | AI Engineer |
| **#11** | Feature | React + Vite + TypeScript Frontend Setup & Design Tokens | Phase 4 | **Queued** | `feature/issue-11-frontend-scaffold` | UI/UX Designer |
| **#12** | Feature | PR Review Dashboard & Detailed Findings Inspector | Phase 4 | **Queued** | `feature/issue-12-review-dashboard` | Frontend Engineer |
| **#13** | Verification | End-to-End Pipeline Integration & Security Audit | Phase 5 | **Queued** | `feature/issue-13-e2e-audit` | Full Team |

---

## Issue Details for Phase 1

### Issue #2: Backend Foundation, Configuration & Database Engine
- **Description**: Configure Python project dependencies using `pyproject.toml`, establish type-safe application configuration using Pydantic Settings, configure async database session manager supporting PostgreSQL (with SQLite for testing/local setups).
- **Acceptance Criteria**:
  - `pyproject.toml` defines all required runtime & dev dependencies (`fastapi`, `uvicorn`, `pydantic-settings`, `sqlalchemy`, `aiosqlite`, `asyncpg`, `pytest`, `pytest-asyncio`, `httpx`).
  - Settings load values from environment with validation and `.env.example` defaults.
  - Async database engine connects and disconnects cleanly during FastAPI lifecycle events.

### Issue #3: Domain ORM Models & Migration Schema
- **Description**: Implement SQLAlchemy declarative models for `Repository`, `PullRequest`, `ReviewRun`, `Finding`, and `WebhookEvent` with proper foreign keys, indices, and timestamp triggers.
- **Acceptance Criteria**:
  - All 5 domain models implemented with relationships and UUID primary keys.
  - Foreign key constraints between `Repository` -> `PullRequest` -> `ReviewRun` -> `Finding`.
  - Enums defined for PR states, ReviewRun statuses, Finding categories, and Finding severities.

### Issue #4: REST API Schemas, Endpoints & Health Route
- **Description**: Implement Pydantic v2 schemas for request validation and response serialization. Build FastAPI router with health check (`/api/v1/health`), repositories CRUD, and review run inspection endpoints.
- **Acceptance Criteria**:
  - Comprehensive schemas with field-level validations.
  - Endpoints return well-structured JSON responses with standard status codes.
  - Proper error handling with informative HTTP error envelopes.

### Issue #5: Automated Backend Unit & Integration Test Suite
- **Description**: Set up `pytest` harness with async test client and isolated in-memory test database. Write tests verifying database operations, model constraints, and API endpoints.
- **Acceptance Criteria**:
  - All tests execute and pass via `pytest`.
  - Zero test flakes.
  - Verified test coverage over health endpoints, repository operations, and finding creations.
