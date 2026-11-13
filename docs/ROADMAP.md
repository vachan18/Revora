# REVORA — Implementation Roadmap & Phase Gate Tracker

## Phase Breakdown & Acceptance Criteria

### [Phase 0] Project Initiation, Architecture Blueprint & Repository Setup
- [x] Initialize Git repository
- [x] Define Master Architecture Specification (`docs/ARCHITECTURE.md`)
- [x] Define Threat Model & Security Posture (`docs/SECURITY.md`)
- [x] Configure `.gitignore`, `.env.example`, and directory structure
- [x] Set up Issue Registry (`docs/ISSUES.md`) & Issue Templates

---

### [Phase 1] Foundation & Core Domain Models (Backend & Database)
- [x] Task 1.1: Backend project setup with FastAPI, Pydantic v2, and Python package configuration
- [x] Task 1.2: Database engine configuration (SQLAlchemy async session, SQLite/PostgreSQL duality)
- [x] Task 1.3: Core domain models: Repositories, PullRequests, ReviewRuns, Findings, WebhookEvents (12 domain models)
- [x] Task 1.4: Pydantic schemas for data validation and API serialization
- [x] Task 1.5: Health check, system info, and core CRUD routes
- [x] Task 1.6: Automated unit & integration tests with `pytest`
- **Acceptance Criteria**:
  - Test suite passes with 100% success on core models, database operations, and API schemas.
  - No mock data used for real backend services.
  - Zero hardcoded secrets.

---

### [Phase 2] REVORA Backend & Database Engineering
- [x] Task 2.0: Modular application package layout (`app.api`, `app.core`, `app.models`, `app.schemas`, `app.services`, `app.repositories`, `app.integrations`, `app.workers`, `app.review_engine`)
- [x] Task 2.0b: Database migrations with Alembic (Initial 12-table schema with indexes and relationships)
- [x] Task 2.0c: Full REST API suite (Auth, Users, Repositories, PRs, Reviews, Findings, Settings, Analytics, Health)
- [x] Task 2.0d: OpenAPI documentation (Swagger UI & ReDoc)
- [x] Task 2.0e: Complete backend test suite (14 passing automated tests)
- [ ] Task 2.1: Webhook HMAC-SHA256 signature verification middleware
- [ ] Task 2.2: Webhook ingestion endpoint (`POST /api/v1/webhooks/github`)
- [ ] Task 2.3: Delivery deduplication & payload persistence
- [ ] Task 2.4: Event router for `pull_request` (opened, synchronize, reopened)
- [ ] Task 2.5: GitHub REST Client service (Diff fetcher, PR metadata, Review Comment poster)
- [ ] Task 2.6: Webhook security & payload test suite
- **Acceptance Criteria**:
  - Tampered or unsigned webhooks are rejected with 401/403.
  - Valid PR events automatically create PullRequest and ReviewRun records in PENDING state.

---

### [Phase 3] REVORA GitHub Integration
- [x] Task 3.1: GitHub App authentication with RS256 JWTs and short-lived installation access tokens
- [x] Task 3.2: Webhook HMAC-SHA256 signature verification & error handling
- [x] Task 3.3: Idempotent webhook delivery processing with `WebhookDelivery` model and deduplication
- [x] Task 3.4: Webhook lifecycle events: `pull_request.opened`, `synchronize`, `reopened`, `closed`, `installation.created`, `installation.deleted`
- [x] Task 3.5: GitHub repository & PR sync endpoints (`/api/v1/integrations/github/...`)
- [x] Task 3.6: PR metadata, changed files, and unified git diff retrieval
- [x] Task 3.7: Connect Frontend Repository Management page to live backend
- [x] Task 3.8: Automated integration test suite with 10 mock-verified test cases
- [x] Task 3.9: Setup and permissions guide (`docs/GITHUB_APP_SETUP.md`)
- **Acceptance Criteria**:
  - Validated RS256 token lifecycle and 50-minute caching.
  - Webhook delivery deduplication prevents redundant runs.
  - Frontend Repository page displays real repositories, owners, branches, installation status, and last sync timestamp.
  - Zero PAT dependencies for permanent architecture.

---

### [Phase 4] Developer Web Interface (Frontend)
- [ ] Task 4.1: React + TypeScript + Vite project bootstrap with Tailwind CSS
- [ ] Task 4.2: Electric violet & midnight navy design system and layout
- [ ] Task 4.3: Repository and Pull Request review overview dashboard
- [ ] Task 4.4: Interactive PR Review Workspace & Diff Viewer with inline findings
- [ ] Task 4.5: Severity filters, search, and manual re-trigger controls
- **Acceptance Criteria**:
  - Clean, responsive UI with accessible contrast and no generic chatbot look.
  - Real-time or polled connection to backend API.

---

### [Phase 5] Verification, End-to-End Testing & Hardening
- [ ] Task 5.1: End-to-end integration test (Webhook -> Diff Parse -> Review -> Finding persistence)
- [ ] Task 5.2: Rate limiting, error handling, and security hardening
- [ ] Task 5.3: Documentation finalization and deployment guide
