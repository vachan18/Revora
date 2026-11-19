# REVORA — Environment Architecture & Isolation Specification

**Milestone**: Cycle 1 — Infrastructure & UAT Stabilization  
**Version**: 1.0.0  
**Status**: Verified & Active  
**Last Updated**: 2026-11-15  

---

## 1. Overview & Architectural Principles

REVORA operates across three distinct, fully isolated environments designed for high security, zero cross-tenant interference, and strict boundary separation:

1. **DEV (Development)**: Local development environment with hot-reloading frontend, backend, PostgreSQL, and Redis containers. SQLite fallback supported for standalone testing.
2. **UAT (User Acceptance Testing)**: Dedicated staging environment containerized under `infrastructure/docker-compose.uat.yml`, featuring automated migration execution on startup, non-root execution, asynchronous Celery workers, and reverse proxy API routing.
3. **PROD (Production Blueprint)**: Isolated production architecture specification (`infrastructure/docker-compose.prod.yml`). In accordance with project policy, this configuration is prepared and validated as a blueprint only and is strictly **NOT** deployed.

---

## 2. Environment Comparison Matrix

| Property | DEV (Local) | UAT (Staging) | PROD (Blueprint Only) |
| :--- | :--- | :--- | :--- |
| **Compose File** | `infrastructure/docker-compose.yml` | `infrastructure/docker-compose.uat.yml` | `infrastructure/docker-compose.prod.yml` |
| **Network** | `revora-local-net` (Bridge) | `revora-uat-net` (Bridge) | `revora-prod-net` (Bridge) |
| **Ingress Point** | `http://localhost:3000` app, `http://localhost:4321` marketing (Direct) | `https://app.uat.revora.dev` app, `https://uat.revora.dev` marketing (Nginx Proxy) | `https://app.revora.dev` app, `https://revora.dev` marketing (Nginx Proxy) |
| **API Routing** | `http://localhost:8000/api/v1` | `location /api/` via Nginx | `location /api/` via Nginx |
| **PostgreSQL Port** | `5432:5432` (Host mapped for dev tools) | **Internal Only** (No host mapping) | **Internal Only** (No host mapping) |
| **Redis Port** | `6379:6379` (Host mapped for dev tools) | **Internal Only** (No host mapping) | **Internal Only** (No host mapping) |
| **Database Migrations**| Automatic on boot (`AUTO_MIGRATE=true`)| Automatic on boot (`AUTO_MIGRATE=true`)| Synchronized migration runner |
| **Background Processing**| Asyncio / Celery Worker | Dedicated Celery Worker (`worker-uat`)| Scaled Celery Workers (`worker-prod`) |
| **Logging Format** | Text (`DEBUG` / `INFO`) | Structured JSON (`INFO`) | Structured JSON (`WARNING`) |
| **Deployment State** | Local | Hosted / Staging Ready | **Blocked / Blueprint Only** |

---

## 3. Network Topology & Service Isolation

```mermaid
flowchart TD
    subgraph Public_Internet["Public Internet"]
        UserBrowser["User Browser (Web / Dashboard)"]
        GitHubWebhook["GitHub App Webhook Ingestion"]
    end

    subgraph UAT_Ingress["Ingress Layer (Nginx Port 80/443)"]
        NginxProxy["Nginx Reverse Proxy & TLS Terminator"]
    end

    subgraph Private_Network["Private Bridge Network (revora-uat-net)"]
        FrontendUAT["revora-frontend-uat (Static SPA)"]
        BackendUAT["revora-backend-uat (FastAPI Gateway)"]
        WorkerUAT["revora-worker-uat (Celery Worker)"]
        PostgresUAT["revora-postgres-uat (PostgreSQL 16)"]
        RedisUAT["revora-redis-uat (Redis 7)"]
    end

    UserBrowser -->|HTTPS :443| NginxProxy
    GitHubWebhook -->|HTTPS :443| NginxProxy

    NginxProxy -->|location /| FrontendUAT
    NginxProxy -->|location /api/| BackendUAT

    BackendUAT -->|SQLAlchemy Async / Pool Pre-Ping| PostgresUAT
    BackendUAT -->|Enqueue Review Tasks| RedisUAT
    WorkerUAT -->|Listen & Consume Tasks| RedisUAT
    WorkerUAT -->|Persist Findings & Job Status| PostgresUAT
```

### Security Boundary Guarantees:
- **No External Database or Cache Exposure**: PostgreSQL and Redis containers do **not** map ports to host network interfaces in UAT or PROD. They are accessible exclusively within the private Docker bridge network (`revora-uat-net` / `revora-prod-net`).
- **Nginx Reverse Proxy Enclosure**: All API and Webhook requests are routed through Nginx `location /api/`, eliminating CORS discrepancies and preventing direct port 8000 exposure to the public web.
- **Frontend Fallback Elimination**: The frontend `resolveApiBaseUrl()` utility defaults to `/api/v1` in hosted modes, guaranteeing that the SPA never falls back to `http://localhost:8000`.

---

## 4. Container Startup & Automated Alembic Migration Orchestrator

The backend container incorporates a POSIX-compliant entrypoint orchestrator (`backend/scripts/entrypoint.sh`):

1. **Pre-flight Connectivity Check**: Invokes `backend/scripts/wait_for_db.py`, polling database readiness with exponential backoff (up to 30 attempts).
2. **Automated Schema Migration**: When `AUTO_MIGRATE=true`, executes `alembic upgrade head` before the web server begins listening on port 8000.
3. **Execution Handoff**: Hands execution over to `uvicorn app.main:app` or `celery worker` via `exec "$@"`.

---

## 5. Asynchronous Worker Architecture (Celery & Redis)

- **Worker Service**: `revora-worker-uat` runs `celery -A app.workers.celery_app worker -l info`.
- **Task Orchestration**: `app.workers.tasks.process_review_job` processes CPU-heavy AST parsing, AI provider queries, and GitHub Review publishing out-of-process.
- **Exponential Backoff**: Transient GitHub API rate limits or network glitches automatically trigger Celery retry with backoff countdown.
- **Graceful Asyncio Fallback**: In non-Redis environments (e.g., local development or lightweight integration tests), webhooks gracefully execute background reviews via `asyncio.create_task`.
