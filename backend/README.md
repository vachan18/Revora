# REVORA — Backend Service

Enterprise-grade AI-powered GitHub Pull Request Review & Security Intelligence Platform Backend, built with Python 3.12, FastAPI, SQLAlchemy 2.0 Async, Pydantic v2, and Celery.

---

## Architecture Overview

The backend is organized into clean domain layers:

- `app.api.v1`: REST API endpoints (Authentication, Users, Repositories, Pull Requests, Reviews, Findings, Settings, Analytics, MCP, Health Probes).
- `app.core`: Settings (`pydantic-settings`), Database engine & session management, JWT authentication & password hashing, multi-tier sliding window rate limiter, structured logging (`JsonLogFormatter`), and OpenTelemetry tracing instrumentation.
- `app.models`: SQLAlchemy 2.0 async ORM models representing the complete domain schema.
- `app.schemas`: Strict Pydantic v2 validation contracts configured with `extra="forbid"` to defend against mass assignment vulnerabilities.
- `app.services`: GitHub App API client, review formatting, status checks, and business logic.
- `app.review_engine`: Multi-stage review engine:
  - `orchestrator.py`: Multi-model AI review coordinator with prompt injection defenses (`<untrusted_diff>`).
  - `ast_engine.py`: Static code analysis visitors and heuristic rule checkers.
  - `repo_intelligence/`: Bounded repository context retrieval (frameworks, conventions, relationships).
  - `fix_generator.py`: Automated before-and-after fix proposals with human approval gates.
  - `test_generator.py`: Unit test suggestion engine for changed functions and edge cases.
- `app.mcp`: Model Context Protocol server exposing tool schemas, token verification, and audit trails.
- `app.integrations.github`: Webhook signature verification (constant-time HMAC-SHA256) and payload processing.

---

## Quick Start (Local Development)

```bash
# 1. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -e ".[dev,test]"

# 3. Apply database migrations
alembic upgrade head

# 4. Run development server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI Swagger UI is available at:
`http://127.0.0.1:8000/docs`

---

## Health Monitoring & Probes

The backend exposes three standardized monitoring endpoints under `/api/v1/health`:

- `GET /api/v1/health`: Overall health and database connectivity summary.
- `GET /api/v1/health/live`: Unprivileged container liveness probe for Docker / Kubernetes.
- `GET /api/v1/health/ready`: Deep dependency readiness probe validating PostgreSQL and Redis connections without leaking credentials or internal hostnames.

---

## Testing & Code Quality

```bash
# Run complete test suite (89 passed)
python -m pytest tests

# Run security hardening tests
python -m pytest tests/test_p9_security_hardening.py

# Run Ruff linter
python -m ruff check .
```
