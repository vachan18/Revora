# REVORA — Monitoring, Observability & Troubleshooting Guide

This guide details health monitoring endpoints, structured logging, OpenTelemetry tracing, and troubleshooting procedures for REVORA across LOCAL and UAT environments.

---

## 1. Health Monitoring & Probes

REVORA provides three dedicated health monitoring endpoints under `/api/v1/health` tailored for container orchestrators (Docker, Kubernetes) and uptime monitors.

### 1.1 Endpoint Overview

| Endpoint | Purpose | Target Consumer | Security Sensitivity |
|---|---|---|---|
| `GET /api/v1/health` | Comprehensive system health summary | Uptime monitors / Pingdom | Low (returns status & version) |
| `GET /api/v1/health/live` | Container liveness check | Docker / K8s `livenessProbe` | None (returns `{"status":"alive"}`) |
| `GET /api/v1/health/ready` | Dependency readiness check | Docker / K8s `readinessProbe` | Low (verifies DB & Redis without exposing credentials) |

### 1.2 Probe Behaviors & Status Codes

#### `GET /api/v1/health/live`
- Returns **HTTP 200 OK** as long as the FastAPI process is running.
- If the event loop is completely blocked or hung, the orchestrator restarts the container.

#### `GET /api/v1/health/ready`
- Evaluates real database connectivity (`SELECT 1`) and Redis connectivity (`PING`).
- In `uat`, if either PostgreSQL or Redis is unreachable, it returns **HTTP 503 Service Unavailable**:
  ```json
  {
    "status": "not_ready",
    "environment": "uat",
    "checks": {
      "database": "connected",
      "redis": "disconnected"
    }
  }
  ```
- If all checks pass, returns **HTTP 200 OK**:
  ```json
  {
    "status": "ready",
    "environment": "uat",
    "checks": {
      "database": "connected",
      "redis": "connected"
    }
  }
  ```
- **Information Protection Guarantee**: Endpoint responses never include connection strings, passwords, hostnames, or internal IP addresses.

---

## 2. Structured Logging

REVORA supports two distinct logging formats configured via `LOG_FORMAT` in `.env`:

### 2.1 Text Format (`LOG_FORMAT=text`)
Used for local interactive development and debugging in console:
```text
2026-11-14 21:30:15,123 | INFO     | app.main:lifespan:19 - Initializing REVORA backend application...
2026-11-14 21:30:15,145 | INFO     | app.main:lifespan:22 - Database connectivity verified.
```

### 2.2 JSON Format (`LOG_FORMAT=json` or `ENVIRONMENT=uat`)
Single-line machine-readable JSON records designed for log forwarders (Fluentd, Promtail, Datadog):
```json
{"timestamp": "2026-11-14T16:00:15.123456+00:00", "level": "INFO", "logger": "app.main", "message": "Initializing REVORA backend application...", "module": "main", "function": "lifespan", "line": 19, "environment": "uat"}
```
If an exception occurs, stack traces are captured inside the `"exception"` key without breaking log formatting.

---

## 3. Distributed Tracing (OpenTelemetry)

OpenTelemetry tracing is enabled by setting `OTEL_ENABLED=true` in the environment.

When activated:
- Spans are generated for incoming FastAPI HTTP requests with paths, method, and response status codes.
- Service name is tagged using `OTEL_SERVICE_NAME` (default: `revora-backend-uat`).
- Safe fallback: if OpenTelemetry libraries are not present, an informative warning is logged and the application proceeds without crashing.

---

## 4. Troubleshooting Playbook

### Issue 1: Database Connection Failure
- **Symptom**: `/api/v1/health/ready` returns HTTP 503; logs show `OperationalError` or `ConnectionRefusedError`.
- **Diagnosis**:
  1. Check PostgreSQL container health:
     ```bash
     docker compose -f infrastructure/docker-compose.uat.yml ps postgres-uat
     ```
  2. Inspect PostgreSQL container logs:
     ```bash
     docker compose -f infrastructure/docker-compose.uat.yml logs postgres-uat
     ```
- **Resolution**:
  - Verify `UAT_POSTGRES_USER` and `UAT_POSTGRES_PASSWORD` match in `.env.uat` and `docker-compose.uat.yml`.
  - Ensure `revora-uat-net` network is operational.

### Issue 2: Redis Connection Failure / Timeouts
- **Symptom**: Logs display `ConnectionError: Error connecting to redis-uat:6379`.
- **Diagnosis**:
  - Check if Redis requires a password and whether `UAT_REDIS_PASSWORD` is correctly supplied in `REDIS_URL`.
- **Resolution**:
  - Format: `redis://:<password>@redis-uat:6379/0`. Ensure leading colon `:` is present when specifying password without username.

### Issue 3: Rate Limit Exceeded (HTTP 429 Too Many Requests)
- **Symptom**: Clients or webhooks receive HTTP 429 with `Retry-After` header.
- **Diagnosis**:
  - Check headers in response: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `Retry-After`.
- **Resolution**:
  - Ensure reverse proxies correctly forward real client IP via `X-Forwarded-For` or `X-Real-IP`.
  - Adjust thresholds (`RATE_LIMIT_IP_PER_MINUTE`, `RATE_LIMIT_WEBHOOK_PER_MINUTE`) if traffic volume exceeds defaults.

### Issue 4: Webhook Signature Rejection (HTTP 401 Unauthorized)
- **Symptom**: GitHub webhook deliveries fail with HTTP 401: `Invalid or missing webhook signature`.
- **Diagnosis**:
  - Webhook payload HMAC does not match `GITHUB_WEBHOOK_SECRET`.
- **Resolution**:
  - Verify that the secret configured in GitHub App settings matches `UAT_GITHUB_WEBHOOK_SECRET` in `.env.uat`.
  - Ensure reverse proxy does not modify the raw request body before passing to FastAPI.

### Issue 5: Unexpected Field Validation Error (HTTP 422 Extra fields not permitted)
- **Symptom**: Requests return `{"detail":[{"type":"extra_forbidden","loc":["body","unexpected_param"],"msg":"Extra inputs are not permitted"}]}`.
- **Diagnosis**:
  - Strict Pydantic models with `extra="forbid"` enforce OWASP mass assignment defense.
- **Resolution**:
  - Review client payload and ensure only documented fields are included.
