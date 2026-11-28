# REVORA — Environment Configuration Dictionary

**Milestone**: Cycle 1 — Infrastructure & UAT Stabilization  
**Version**: 1.0.0  
**Status**: Complete & Verified  

---

## 1. Environment Variable Reference Guide

This document provides the definitive configuration dictionary for REVORA across all three operational tiers (**DEV**, **UAT**, **PROD**).

---

## 2. Server & Core Application Variables

| Variable | Scope | Type | Secret? | Default (DEV) | UAT / PROD Requirement | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ENVIRONMENT` | All | String | No | `development` | `uat` / `production` | Operational environment tier identifier. |
| `APP_HOST` | Backend | String | No | `0.0.0.0` | `0.0.0.0` | Host binding address for Uvicorn web server. |
| `APP_PORT` | Backend | Integer | No | `8000` | `8000` | Port for backend REST API. |
| `PROJECT_NAME` | Backend | String | No | `REVORA` | `REVORA` | Application name used in OpenAPI and log prefixes. |
| `API_V1_STR` | Backend | String | No | `/api/v1` | `/api/v1` | URL prefix for version 1 API endpoints. |
| `LOG_LEVEL` | Backend | String | No | `INFO` | `INFO` (UAT) / `WARNING` (PROD) | Python logging threshold (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |
| `LOG_FORMAT` | Backend | String | No | `text` | `json` | Log formatting (`text` for human readability, `json` for Datadog/ELK). |
| `FRONTEND_URL` | Backend | URL | No | `http://localhost:5173` | `https://app.uat.revora.dev` / `https://app.revora.dev` | Public URL of the frontend SPA application (the apex domain serves the marketing site). |
| `CORS_ORIGINS` | Backend | JSON List | No | `["http://localhost:5173", ...]` | `["https://app.uat.revora.dev"]` | Permitted origins for Cross-Origin Resource Sharing. |
| `OTEL_ENABLED` | Backend | Boolean | No | `false` | `false` (UAT) / `true` (PROD) | Enable OpenTelemetry tracing and metrics export. |
| `OTEL_SERVICE_NAME`| Backend | String | No | `revora-backend` | `revora-backend-uat` / `revora-backend-prod` | Service identifier reported to OpenTelemetry collector. |

---

## 3. Database & Cache Variables

| Variable | Scope | Type | Secret? | Default (DEV) | UAT / PROD Requirement | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `DATABASE_URL` | Backend / Worker | String | **Yes** | `sqlite+aiosqlite:///./revora.db` | `postgresql+asyncpg://user:pass@host:5432/db` | Async SQLAlchemy database connection URL. |
| `DATABASE_ECHO` | Backend | Boolean | No | `false` | `false` | Log raw SQL statements to stdout (dev debugging only). |
| `AUTO_MIGRATE` | Backend / Worker | Boolean | No | `true` (Backend) / `false` (Worker) | `true` (Backend) / `false` (Worker) | Automatically run `alembic upgrade head` on container boot. |
| `REDIS_URL` | Backend / Worker | String | **Yes** | `redis://localhost:6379/0` | `redis://:pass@host:6379/0` | Redis connection URL for caching and rate limiting. |
| `CELERY_BROKER_URL`| Backend / Worker | String | **Yes** | `redis://localhost:6379/0` | `redis://:pass@host:6379/0` | Celery task message broker connection string. |
| `CELERY_RESULT_BACKEND`| Backend / Worker | String | **Yes** | `redis://localhost:6379/0` | `redis://:pass@host:6379/0` | Celery task state and result persistence backend. |
| `USE_CELERY` | Backend | Boolean | Yes in `uat`/`staging`/`prod`/`production` | `false` | `true` | Route background review tasks to out-of-process Celery workers. **Required in hosted environments**: the app refuses to start without it. See [Durable Review Jobs](../operations/durable-review-jobs.md). |
| `REVIEW_JOB_MAX_ATTEMPTS` | Backend | Integer | No | `5` | `5` | Attempts before a review job is dead-lettered. |
| `REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS` | Backend / Worker | Integer | No | `20` | `20` | How often a running review job renews its lease. |
| `REVIEW_JOB_LEASE_SECONDS` | Backend / Worker | Integer | No | `60` | `60` | Job lease; must be at least 3 x `REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS`. A dead worker's job is recovered within lease + sweep interval. |
| `REVIEW_JOB_SOFT_TIME_LIMIT_SECONDS` / `REVIEW_JOB_HARD_TIME_LIMIT_SECONDS` | Backend | Integer | No | `600` / `660` | `600` / `660` | Celery time limits for review jobs. |
| `REVIEW_JOB_RETRY_BASE_SECONDS` / `REVIEW_JOB_RETRY_MAX_SECONDS` | Backend | Integer | No | `15` / `900` | `15` / `900` | Exponential retry backoff base and cap. |
| `REVIEW_JOB_REDISPATCH_AFTER_SECONDS` / `REVIEW_JOB_SWEEP_INTERVAL_SECONDS` | Backend | Integer | No | `120` / `15` | `120` / `15` | Sweeper redispatch age and period. The period must not exceed the lease. |
| `AI_MODEL_PRICING_JSON` | Backend, Worker | JSON | No | unset | `{"anthropic": {"claude-opus-5-5": {"input": 4, "output": 20}}}` | Adds or corrects AI model list prices (USD per million tokens) for cost estimates and budgets. Validated at startup. See [AI Observability](../operations/ai-observability.md). |
| `METRICS_TOKEN` | Backend | Secret | Recommended | unset | `<random>` | Bearer token for `GET /metrics`; the endpoint is disabled (404) in hosted environments until set. |
| `WEBHOOK_PRUNE_HOUR_UTC` / `NOTIFICATION_PRUNE_HOUR_UTC` / `DIGEST_DISPATCH_HOUR_UTC` | Beat | Integer | No | `2` / `3` / `8` | same | UTC hour (0–23) of each daily maintenance run (the digest hour drives both the daily and the weekly digest run). See [Periodic Maintenance](../operations/periodic-maintenance.md). |
| `WEBHOOK_RETENTION_DAYS` | Worker | Integer | No | `30` | `30` | Webhook delivery logs older than this are deleted daily. |
| `NOTIFICATION_RETENTION_DAYS` / `NOTIFICATION_ARCHIVE_PRUNE_DAYS` | Worker | Integer | No | `90` / `180` | `90` / `180` | Read notifications are archived, then deleted, after these ages. Security/critical/high are kept. |
| `DIGEST_DISPATCH_ENABLED` | Worker | Boolean | No | `false` | `true` only after UAT sign-off | Enables the daily and weekly digest emails. Refuses to run on the mock email provider in hosted environments. |
| `EMAIL_PROVIDER` / `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_FROM_EMAIL` | Worker | Mixed | `SMTP_PASSWORD` **Yes** | `mock` / unset / `587` / unset / unset / `notifications@revora.dev` | `smtp` + real host | Email delivery used by the digest. |

---

## 4. Security & Cryptography Variables

| Variable | Scope | Type | Secret? | Default (DEV) | UAT / PROD Requirement | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `SECRET_KEY` | Backend / Worker | String | **Yes** | Dev fallback (32+ chars) | **Required** (32+ chars high entropy) | Secret key for JWT generation and cryptographic signatures. |
| `ALGORITHM` | Backend | String | No | `HS256` | `HS256` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Backend | Integer | No | `1440` (24h) | `1440` | Lifetime in minutes for authentication tokens. |
| `ENCRYPTION_KEY` | Backend | String | **Yes** | Dev fallback (32 bytes) | **Required** (32 bytes AES-256 key) | Encryption key for securing sensitive database columns at rest. |
| `RATE_LIMIT_PER_MINUTE` | Backend | Integer | No | `120` | `120` (IP) / `300` (User) | Sliding window rate limit threshold per client. |

---

## 5. GitHub Integration Variables

| Variable | Scope | Type | Secret? | Default (DEV) | UAT / PROD Requirement | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GITHUB_APP_ID` | Backend / Worker | String | No | `None` | **Required** | GitHub App numeric Application ID. |
| `GITHUB_PRIVATE_KEY` | Backend / Worker | String | **Yes** | `None` | **Required** (PEM Format) | GitHub App private key for authenticating as an installation. |
| `GITHUB_APP_PRIVATE_KEY` | Backend / Worker | String | **Yes** | `None` | Alias for `GITHUB_PRIVATE_KEY` | Maintained for backward compatibility. |
| `GITHUB_WEBHOOK_SECRET` | Backend | String | **Yes** | `None` | **Required** | HMAC-SHA256 secret for validating webhook payloads. |
| `GITHUB_CLIENT_ID` | Backend | String | No | `None` | Optional | GitHub OAuth client ID for user login. |
| `GITHUB_CLIENT_SECRET` | Backend | String | **Yes** | `None` | Optional | GitHub OAuth client secret for user login. |

---

## 6. Frontend Environment Variables

| Variable | Scope | Type | Secret? | Default (DEV) | UAT / PROD Requirement | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `VITE_API_URL` | Frontend | URL | No | Empty (Auto-resolves) | `/api/v1` or empty | Base API endpoint prefix. Never falls back to localhost. |
| `VITE_GITHUB_APP_NAME` | Frontend | String | No | `revora-dev` | `revora-uat` / `revora` | GitHub App public slug for install redirect flows. |
