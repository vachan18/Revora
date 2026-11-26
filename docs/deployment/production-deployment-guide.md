# Production Deployment & Infrastructure Guide

## 1. Scope & Architecture Blueprint

This guide documents the enterprise production deployment architecture for REVORA (Issue #66).

REVORA is architected as a modular, horizontally scalable service:
- **Web / API Layer**: FastAPI ASGI running under `gunicorn` with `uvicorn.workers.UvicornWorker` (4+ workers).
- **Frontend Layer**: Production Vite build served statically via high-performance Nginx with caching headers, gzip, and security headers.
- **Asynchronous Worker Layer**: Celery workers consuming tasks from Redis broker for AST diff chunking, multi-model LLM inference, and check-run reporting.
- **Data Persistence**: Cloud-managed PostgreSQL 15+ with SSL, connection pooling, and automated point-in-time recovery.
- **Caching & Rate Limiting**: Redis 7+ in standalone or clustered mode.

---

## 2. Infrastructure Configuration Blueprint

Reference implementation file: `infrastructure/docker-compose.prod.example.yml`.

### System Requirements
- **CPU**: 4 vCPUs minimum (8 vCPUs recommended for high review throughput).
- **RAM**: 8 GB minimum (16 GB recommended).
- **Storage**: 50 GB SSD for logs, temporary git diff clones, and caching.
- **Network**: Outbound HTTPS to GitHub API (`api.github.com`), AI Providers (Gemini, OpenAI, Anthropic), and inbound HTTPS on port 443.

---

## 3. Environment Variables & Secret Configuration

Production environments require strict secret entropy:

```bash
# Environment
ENVIRONMENT=production
LOG_LEVEL=INFO
LOG_FORMAT=json
APP_HOST=0.0.0.0
APP_PORT=8000
FRONTEND_URL=https://app.revora.com

# Database (PostgreSQL)
DATABASE_URL=postgresql+asyncpg://revora_prod:STRONG_DB_PASS@postgres.internal:5432/revora_production
DATABASE_ECHO=false
AUTO_MIGRATE=false

# Security & Secrets (Must exceed 32 random characters)
SECRET_KEY=<generate: python -c "import secrets; print(secrets.token_urlsafe(48))">
ENCRYPTION_KEY=<generate: python -c "import secrets; print(secrets.token_urlsafe(48))">
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Redis & Celery
REDIS_URL=redis://:STRONG_REDIS_PASS@redis.internal:6379/0
CELERY_BROKER_URL=redis://:STRONG_REDIS_PASS@redis.internal:6379/0
CELERY_RESULT_BACKEND=redis://:STRONG_REDIS_PASS@redis.internal:6379/0
USE_CELERY=true

# GitHub App Integration
GITHUB_APP_ID=123456
GITHUB_APP_PRIVATE_KEY_PATH=/run/secrets/github_app.pem
GITHUB_WEBHOOK_SECRET=prod_github_webhook_secret_minimum_32_chars
GITHUB_CLIENT_ID=Iv1.xxxxxxxxxxxx
GITHUB_CLIENT_SECRET=prod_github_oauth_client_secret

# AI Providers
AI_PROVIDER=gemini
AI_MODEL_NAME=gemini-1.5-pro
GEMINI_API_KEY=your_production_gemini_api_key_here
```

---

## 4. Step-by-Step Deployment Procedure

### Step 1: Pre-Flight Database Migration
Run database migrations using the standalone migration runner:
```bash
docker run --rm \
  --env-file /etc/revora/prod.env \
  ghcr.io/vachan18/revora-backend:latest \
  alembic upgrade head
```

### Step 2: Launch Services with Docker Compose
```bash
docker compose -f infrastructure/docker-compose.prod.example.yml up -d
```

### Step 3: Verify Health Checks
```bash
curl -f https://app.revora.com/api/v1/health/ready
```
Ensure response is `200 OK` with all subsystems marked `connected`.

### Step 4: Validate GitHub Webhook Delivery
Send a ping event from the GitHub App settings and verify that `200 OK` is returned and logged in the audit trail.
