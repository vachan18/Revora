# REVORA — Local Development & Setup Guide

This guide details how to set up, run, and test the REVORA platform in the **LOCAL** environment for development and debugging.

---

## 1. Prerequisites

Before starting, ensure the following software is installed on your local machine:

- **Python**: 3.15 (see `backend/.python-version`)
- **Node.js**: 26.x (see `.nvmrc`)
- **Git**: 2.40+
- **Docker & Docker Compose**: (Optional, recommended for PostgreSQL & Redis)

---

## 2. Quick Start Options

You can run REVORA locally using either **Containerized Mode** (Docker Compose) or **Native Process Mode** (direct virtualenv and Vite).

### Option A: Containerized Mode (Docker Compose)

The fastest way to spin up PostgreSQL, Redis, Backend, and Frontend together:

```bash
# 1. Clone repository and navigate to workspace
cd revora-main

# 2. Copy the environment template
cp .env.example .env

# 3. Launch all services via Docker Compose
docker compose -f infrastructure/docker-compose.yml up --build -d

# 4. View container status
docker compose -f infrastructure/docker-compose.yml ps
```

Services will be available at:
- **Frontend**: [http://localhost:3000](http://localhost:3000) (or mapped port)
- **Backend API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **PostgreSQL**: `localhost:5432` (user: `revora_user`, db: `revora_db`)
- **Redis**: `localhost:6379`

To view logs:
```bash
docker compose -f infrastructure/docker-compose.yml logs -f backend
```

To shut down:
```bash
docker compose -f infrastructure/docker-compose.yml down
```

---

### Option B: Native Process Mode (Recommended for Active Feature Development)

#### 1. Backend Setup

```bash
cd backend

# Create and activate virtual environment
python -m venv .venv

# On Linux/macOS:
source .venv/bin/activate
# On Windows PowerShell:
.venv\Scripts\Activate.ps1

# Install package dependencies
pip install -e ".[dev,test]"

# Run database migrations
alembic upgrade head

# Start backend development server with hot-reload
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The interactive OpenAPI Swagger UI will be accessible at:
[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

#### 2. Frontend Setup

In a new terminal window:

```bash
cd frontend

# Install node modules
npm ci

# Start frontend dev server
npm run dev -- --host 127.0.0.1 --port 5173
```

The frontend dashboard will be available at:
[http://127.0.0.1:5173](http://127.0.0.1:5173)

---

## 3. Database Management & Migrations

REVORA uses SQLAlchemy 2.0 with Alembic for asynchronous migrations.

- **Apply all migrations**:
  ```bash
  cd backend && alembic upgrade head
  ```
- **Create a new migration after editing models**:
  ```bash
  cd backend && alembic revision --autogenerate -m "describe_changes"
  ```
- **Rollback one revision**:
  ```bash
  cd backend && alembic downgrade -1
  ```

---

## 4. Local Health Verification

Verify backend and service status using curl or your browser:

- **Basic Health**:
  ```bash
  curl http://127.0.0.1:8000/api/v1/health
  # Response: {"status":"healthy","database":"connected","version":"0.1.0"}
  ```
- **Liveness Probe**:
  ```bash
  curl http://127.0.0.1:8000/api/v1/health/live
  # Response: {"status":"alive"}
  ```
- **Readiness Probe**:
  ```bash
  curl http://127.0.0.1:8000/api/v1/health/ready
  # Response: {"status":"ready","environment":"development","checks":{"database":"connected","redis":"skipped"}}
  ```

---

## 5. Running Tests Locally

Run all unit, integration, and security tests:

```bash
# Backend pytest suite (89 tests)
cd backend && python -m pytest tests

# Backend security hardening suite
cd backend && python -m pytest tests/test_p9_security_hardening.py

# Backend linter
cd backend && python -m ruff check .

# Frontend vitest suite
cd frontend && npm test

# Frontend linter
cd frontend && npm run lint

# Frontend production build check
cd frontend && npm run build
```
