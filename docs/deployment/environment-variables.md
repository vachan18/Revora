# REVORA — Environment Variables Reference

This document provides a comprehensive specification of all environment variables supported across the **LOCAL** and **UAT** environments.

> [!WARNING]
> Never commit actual values for secret keys, webhook secrets, database credentials, or API keys to version control. Use `.env.example` as a template and provide secrets via environment injection.

---

## 1. Application & Server Configuration

| Variable Name | Type | Default | Required in UAT | Description |
|---|---|---|:---:|---|
| `ENVIRONMENT` | string | `development` | Yes | Active runtime environment: `development` or `uat`. Activates strict logging and readiness checks. |
| `PROJECT_NAME` | string | `REVORA` | No | Display name used in OpenAPI and logs. |
| `APP_HOST` | string | `0.0.0.0` | No | Network interface binding. |
| `APP_PORT` | integer | `8000` | No | Listening port for FastAPI backend. |
| `API_V1_STR` | string | `/api/v1` | No | URL prefix for V1 REST endpoints. |
| `FRONTEND_URL` | string | `http://localhost:5173` | Yes | Primary URL of the frontend UI; used for CORS and email links. |
| `UAT_DOMAIN` | string | `None` | Yes (in UAT) | Domain name for the hosted UAT environment (e.g. `uat.revora.dev`). |
| `CORS_ORIGINS` | JSON list | `["http://localhost:5173", ...]` | Yes | Allowed origins for cross-origin resource sharing. |
| `VITE_MARKETING_URL` | build arg (frontend) | `http://localhost:4321` | Yes (UAT/prod) | Public marketing site URL inlined into the app's brand links. Set from `UAT_MARKETING_URL` / `PROD_MARKETING_URL` in compose. |
| `PUBLIC_APP_URL` | build arg (marketing) | `http://localhost:5173` | Yes (UAT/prod) | App URL inlined into the marketing site's "Get Started" links. Set from `UAT_FRONTEND_URL` / `PROD_FRONTEND_URL` in compose. |
| `LOG_LEVEL` | string | `INFO` | No | Python logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). |
| `LOG_FORMAT` | string | `text` | Yes (`json`) | Format of log messages: `text` (human-readable) or `json` (structured JSON). |

---

## 2. Database & Cache Configuration

| Variable Name | Type | Default | Sensitive | Description |
|---|---|---|:---:|---|
| `DATABASE_URL` | string | `sqlite+aiosqlite:///./revora.db` | **Yes** | SQLAlchemy async connection URI. In UAT: `postgresql+asyncpg://<user>:<password>@postgres-uat:5432/<db>`. |
| `DATABASE_ECHO` | boolean | `false` | No | If true, logs all raw SQL queries. Keep false in UAT for performance. |
| `REDIS_URL` | string | `None` | **Yes** | Redis connection URI for rate limiting and task queues. Example: `redis://:<password>@redis-uat:6379/0`. |

---

## 3. Security, Authentication & Cryptography

| Variable Name | Type | Default | Sensitive | Description |
|---|---|---|:---:|---|
| `SECRET_KEY` | string | `None` | **CRITICAL** | Secret key used for signing JWT access tokens and state parameters. Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `ENCRYPTION_KEY` | string | `None` | **CRITICAL** | 32-byte Fernet key used to encrypt AI API keys and OAuth tokens stored at rest in the database. Must differ from `SECRET_KEY`. |

**Startup validation in hosted environments (`uat`, `staging`, `prod`, `production`, Issue #224).** The backend refuses to start, listing every problem in one error without echoing values, when:
- `SECRET_KEY`, `ENCRYPTION_KEY`, `GITHUB_WEBHOOK_SECRET`, or `METRICS_TOKEN` (when set) is missing, shorter than 32 characters, a known default, a placeholder (`change-this…`, `REPLACE_WITH…`, `${…}`), a repeated or sequential pattern, or low-entropy;
- `SECRET_KEY` equals `ENCRYPTION_KEY`;
- `GITHUB_APP_ID` is set without a strong `GITHUB_WEBHOOK_SECRET` and a private key, or `GITHUB_CLIENT_ID` without `GITHUB_CLIENT_SECRET`;
- `DATABASE_URL` is SQLite, or `DATABASE_URL` / `REDIS_URL` / `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` embed a default or placeholder password (`postgres`, `password`, `changeme`, `redis`, …);
- `COOKIE_SAMESITE=none` or `CORS_ORIGINS` contains `*`.
| `ACCESS_TOKEN_EXPIRE_MINUTES` | integer | `1440` (24h) | No | Validity duration of issued JWT authentication tokens. |

---

## 4. Rate Limiting Limits

| Variable Name | Type | Default | Description |
|---|---|---|---|
| `RATE_LIMIT_TOKEN_PER_MINUTE` | integer | `300` | Maximum requests per minute for authenticated API bearer tokens. |
| `RATE_LIMIT_IP_PER_MINUTE` | integer | `120` | Maximum requests per minute for unauthenticated public IP addresses. |
| `RATE_LIMIT_AUTH_PER_MINUTE` | integer | `20` | Maximum requests per minute per IP for `/api/v1/auth/login` and `/register`. |
| `RATE_LIMIT_WEBHOOK_PER_MINUTE`| integer | `180` | Maximum webhook requests per minute per IP for `/api/v1/webhooks/github`. |
| `RATE_LIMIT_FAIL_CLOSED` | boolean | unset | Redis-outage policy for the auth/token/IP tiers. Unset → `true` in `uat`/`staging`/`prod`/`production` (requests get `503 RATE_LIMIT_UNAVAILABLE`), `false` in development (per-process in-memory fallback). Webhook ingestion tiers always use the in-memory fallback. Setting `false` in a hosted environment logs a startup warning. |

---

## 5. GitHub App & Webhook Credentials

| Variable Name | Type | Default | Sensitive | Description |
|---|---|---|:---:|---|
| `GITHUB_APP_ID` | string | `None` | No | GitHub App identification number. |
| `GITHUB_APP_PRIVATE_KEY_PATH` | string | `None` | **CRITICAL** | Path to the `.pem` private key file used for GitHub App installation token generation. |
| `GITHUB_PRIVATE_KEY` | string | `None` | **CRITICAL** | Direct RSA private key string (alternative to file path for container injection). |
| `GITHUB_WEBHOOK_SECRET` | string | `None` | **CRITICAL** | Secret HMAC string configured in GitHub App webhook settings for signature verification. |
| `GITHUB_CLIENT_ID` | string | `None` | No | GitHub OAuth client ID for user login. |
| `GITHUB_CLIENT_SECRET` | string | `None` | **CRITICAL** | GitHub OAuth client secret for user login. |

---

## 6. AI Providers & Model Settings

| Variable Name | Type | Default | Sensitive | Description |
|---|---|---|:---:|---|
| `AI_PROVIDER` | string | `gemini` | No | Primary active AI provider: `gemini`, `openai`, `anthropic`, `groq`, or `ollama`. |
| `AI_MODEL_NAME` | string | `gemini-1.5-pro`| No | Model name passed to the provider API. |
| `GEMINI_API_KEY` | string | `None` | **CRITICAL** | Google AI Studio / Gemini API key. |
| `OPENAI_API_KEY` | string | `None` | **CRITICAL** | OpenAI API key. |
| `ANTHROPIC_API_KEY` | string | `None` | **CRITICAL** | Anthropic Claude API key. |
| `GROQ_API_KEY` | string | `None` | **CRITICAL** | Groq Cloud API key. |
| `OLLAMA_BASE_URL` | string | `http://localhost:11434` | No | Base URL for local Ollama instances. |

---

## 7. Review Engine Guardrails & Limits

| Variable Name | Type | Default | Description |
|---|---|---|---|
| `MAX_DIFF_BYTES` | integer | `2097152` | Maximum `diff_text` size (bytes) accepted by `/reviews/analyze-diff` and `/reviews/scan-static`. Larger request bodies get `413 PAYLOAD_TOO_LARGE` before JSON parsing. |
| `MAX_DIFF_FILES` | integer | `300` | Maximum files per submitted diff (`422 VALIDATION_ERROR` above it); the static scanner also caps scanned files at this value. |
| `MAX_DIFF_LINES` | integer | `50000` | Maximum diff lines (`422 VALIDATION_ERROR` above it); larger webhook diffs skip static analysis. |
| `MAX_SCAN_FILE_SIZE` | integer | `1048576` | Per-file byte limit for static scanning; larger files are skipped with a finding. |
| `MAX_SCAN_FILE_LINES` | integer | `10000` | Per-file line limit for static scanning. |
| `SCANNER_TIMEOUT_SECONDS` | float | `10.0` | Hard deadline per scanner run; the scanner's whole process group is killed on timeout or cancellation. |
| `SCANNER_CONCURRENCY_LIMIT` | integer | `4` | Maximum scanner tasks running at once per worker event loop. |
| `SCANNER_MAX_MEMORY_MB` | integer | `1024` | Address-space limit (`RLIMIT_AS`) for each scanner process on Linux. |
| `SCANNER_MAX_FILE_WRITE_MB` | integer | `64` | Largest file a scanner process may write (`RLIMIT_FSIZE`) on Linux. |
| `CONFIDENCE_THRESHOLD_TO_COMMENT` | float | `0.75` | Minimum AI confidence score required before publishing an inline GitHub review comment. |

**Scanner sandbox (Issue #226).** Scanner binaries run on untrusted PR content with an allowlisted environment (only `PATH`, locale and Windows system variables; `HOME`/`TMP` point into a per-scan 0700 workspace), CPU/memory/file-size/core limits and their own process group on Linux, output capped at 2 MB per stream, and `ruff --isolated --no-cache`. Restrict network egress for worker containers at the orchestration layer; the sandbox does not block network access by itself.

---

## 8. Observability & Telemetry

| Variable Name | Type | Default | Description |
|---|---|---|---|
| `OTEL_ENABLED` | boolean | `false` | Enables OpenTelemetry tracing instrumentation. |
| `OTEL_SERVICE_NAME` | string | `revora-backend` | Service name tag applied to emitted OpenTelemetry spans. |
