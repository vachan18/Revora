# REVORA — Hosted UAT (User Acceptance Testing) Setup & Deployment Guide

This document details the configuration, deployment, and operational procedures for the hosted **User Acceptance Testing (UAT)** environment.

> [!IMPORTANT]
> **Environment Boundary Rule**: In Phase 9, REVORA operates exclusively across two environments: **LOCAL** and **UAT**. Production is intentionally not configured or deployed in this phase.

---

## 1. UAT Architecture Overview

The UAT environment mimics production architecture while remaining completely isolated from local development and any future production databases.

```
                          [ Internet / GitHub Webhooks ]
                                       │
                                       ▼ HTTPS (Port 443)
                        ┌───────────────────────────────┐
                        │   Ingress / TLS Reverse Proxy │
                        │      (NGINX / Cloudflare)     │
                        └──────────────┬────────────────┘
                                       │
                ┌──────────────────────┴──────────────────────┐
                ▼ Port 80                                     ▼ Port 8000
    ┌───────────────────────┐                     ┌───────────────────────────┐
    │  revora-frontend-uat  │                     │    revora-backend-uat     │
    │     (Nginx SPA)       │                     │    (FastAPI + Python)     │
    └───────────────────────┘                     └─────────────┬─────────────┘
                                                                │
                                            ┌───────────────────┴───────────────────┐
                                            ▼ Port 5432                             ▼ Port 6379
                               ┌───────────────────────────┐           ┌───────────────────────────┐
                               │   postgres-uat (Postgres) │           │    redis-uat (Redis Cache)│
                               │ [revora_postgres_uat_data]│           │  [revora_redis_uat_data]  │
                               └───────────────────────────┘           └───────────────────────────┘
                                                Internal Docker Network: revora-uat-net
```

### Key Isolation Characteristics
- **Dedicated Database**: `postgres-uat` with separate credentials and isolated volume `revora_postgres_uat_data`.
- **Dedicated Cache**: `redis-uat` with required password authentication and persistent AOF storage.
- **Dedicated GitHub App**: A distinct GitHub App registered for UAT webhooks targeting `https://uat.revora.dev/api/v1/webhooks/github`.
- **Structured JSON Logging**: Logs emitted as single-line JSON records formatted for cloud log aggregators (Datadog, CloudWatch, Loki).
- **Health Probes**: Unprivileged liveness probe (`/health/live`) and dependency readiness probe (`/health/ready`).

---

## 2. Environment Prerequisites

Before initiating UAT deployment, prepare the following on the UAT host server:

1. **Docker Engine**: 24.0+ with Docker Compose v2.
2. **Domain & DNS**: Two records pointing to the host IP: the apex `uat.revora.dev` (marketing site + `/api/` webhooks) and `app.uat.revora.dev` (application SPA). One SAN certificate covers both.
3. **Dedicated GitHub App**:
   - Webhook URL: `https://<UAT_DOMAIN>/api/v1/webhooks/github`
   - Webhook secret: Strong random HMAC secret.
   - Permissions: Pull Requests (Read & Write), Checks (Read & Write), Contents (Read-only).
4. **Secrets**:
   - Strong 32+ character `UAT_SECRET_KEY`
   - Strong PostgreSQL password `UAT_POSTGRES_PASSWORD`
   - Strong Redis password `UAT_REDIS_PASSWORD`

---

## 3. UAT Deployment via Docker Compose

### Step 1: Create the UAT Environment Configuration

Create a `.env.uat` file on the deployment host:

```bash
# Core
ENVIRONMENT=uat
PROJECT_NAME=REVORA
LOG_LEVEL=INFO
LOG_FORMAT=json
UAT_DOMAIN=uat.revora.dev
UAT_FRONTEND_URL=https://app.uat.revora.dev
UAT_MARKETING_URL=https://uat.revora.dev
UAT_CORS_ORIGINS=["https://app.uat.revora.dev"]

# Database & Cache
UAT_POSTGRES_USER=revora_uat_user
UAT_POSTGRES_PASSWORD=generate_a_secure_password_here
UAT_POSTGRES_DB=revora_uat_db
UAT_REDIS_PASSWORD=generate_a_secure_redis_pass_here

# Security
UAT_SECRET_KEY=generate_min_32_characters_random_hex_string_here

# GitHub App (UAT)
UAT_GITHUB_APP_ID=123456
UAT_GITHUB_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----\n...\n-----END RSA PRIVATE KEY-----"
UAT_GITHUB_WEBHOOK_SECRET=your_uat_webhook_hmac_secret
```

### Step 2: Build and Launch UAT Services

```bash
# Build and run containers in detached mode using UAT compose configuration
docker compose --env-file .env.uat -f infrastructure/docker-compose.uat.yml up --build -d
```

### Step 3: Run Database Migrations

Once `postgres-uat` is healthy, run Alembic migrations inside the backend container:

```bash
docker compose -f infrastructure/docker-compose.uat.yml exec backend-uat alembic upgrade head
```

### Step 4: Verify Service Health

Inspect container status:

```bash
docker compose -f infrastructure/docker-compose.uat.yml ps
```

All 4 services should report `healthy` or `running`:
- `revora-postgres-uat` (healthy)
- `revora-redis-uat` (healthy)
- `revora-backend-uat` (healthy)
- `revora-frontend-uat` (running)

---

## 4. Verification & Smoke Testing Checklist

Execute the following smoke tests against the UAT environment:

| Step | Action | Expected Result | Verified |
|---|---|---|:---:|
| 1 | `curl -i https://uat.revora.dev/api/v1/health/live` | HTTP 200 `{"status":"alive"}` | [ ] |
| 2 | `curl -i https://uat.revora.dev/api/v1/health/ready` | HTTP 200 `{"status":"ready","environment":"uat","checks":{"database":"connected","redis":"connected"}}` | [ ] |
| 3 | Access `https://uat.revora.dev` and `https://app.uat.revora.dev` in browser | Marketing site and SPA load without console errors; "Get Started" links to the app subdomain | [ ] |
| 4 | Open a Pull Request in designated UAT test repository | Webhook delivered, HMAC validated, review job queued | [ ] |
| 5 | Verify automated review comment on GitHub PR | Inline comments and summary published by REVORA UAT Bot | [ ] |
| 6 | Check backend logs: `docker compose logs -f backend-uat` | JSON log records with level `INFO`, no uncaught exceptions | [ ] |

---

## 5. Rollback & Maintenance Procedures

- **Graceful Shutdown**:
  ```bash
  docker compose -f infrastructure/docker-compose.uat.yml down
  ```
- **Restarting Stack**:
  ```bash
  docker compose -f infrastructure/docker-compose.uat.yml restart
  ```
- **Database Backup**:
  ```bash
  docker compose -f infrastructure/docker-compose.uat.yml exec postgres-uat pg_dump -U revora_uat_user revora_uat_db > uat_backup_$(date +%Y%m%d).sql
  ```
