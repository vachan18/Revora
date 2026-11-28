# Production Monitoring, Alerting & Observability Guide

## 1. Observability Stack Overview

REVORA provides an enterprise-ready observability architecture comprising:
1. **Application Health Probes**: Liveness and readiness HTTP endpoints (`/api/v1/health`, `/api/v1/health/ready`).
2. **OpenTelemetry (OTEL) Metrics & Tracing**: Distributed tracing of webhook ingestion, AST analysis, and AI model latency.
3. **Structured JSON Logging**: Standardized JSON logs with trace correlation (`trace_id`, `request_id`, `tenant_id`).
4. **System Status & Telemetry**: Dynamic runtime analytics (`/api/v1/system/status`).

---

## 2. Health Endpoints & Probe Contracts

| Endpoint | Method | Expected Code | Purpose | Orchestrator Role |
|---|:---:|:---:|---|---|
| `/api/v1/health` | GET | `200 OK` | Fast process liveness check | Kubernetes Liveness Probe |
| `/api/v1/health/ready` | GET | `200 OK` or `503 Service Unavailable` | Deep readiness check: DB connection, Redis pool | Kubernetes Readiness Probe |
| `/api/v1/system/status` | GET | `200 OK` | Runtime telemetry, worker queue depths, memory, uptime | Status dashboards |

### Sample Readiness Response (`200 OK`):
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "database": "connected",
  "redis": "connected",
  "timestamp": "2026-11-15T10:00:00Z"
}
```

---

## 3. Key Operational SLIs & Alerting Rules

REVORA defines Prometheus-compatible Service Level Indicators (SLIs) and Service Level Objectives (SLOs):

### Alerting Rules Matrix

| Alert Name | Condition | Severity | Action |
|---|---|:---:|---|
| `RevoraHighErrorRate` | 5xx responses > 1% over 5m | **Critical (P0)** | Page On-Call SRE. Check DB pool and logs for uncaught exceptions. |
| `RevoraDatabaseUnhealthy` | `/api/v1/health/ready` database != "connected" for 2m | **Critical (P0)** | Check PostgreSQL connection pool, replica lag, and CPU. |
| `RevoraHighWebhookLatency` | Webhook ingestion p95 > 2,000ms over 5m | **Warning (P1)** | Inspect worker queue depth and rate limiting subsystem. |
| `RevoraReviewEngineQueueStall` | `revora_review_queue_depth` > 50 for > 10m, or `revora_review_queue_oldest_age_seconds` > 600 | **Warning (P1)** | Check that `beat` and workers are running; scale up Celery workers. Metrics: see [Durable Review Jobs](durable-review-jobs.md). |
| `RevoraReviewJobDeadLetter` | `revora_review_jobs{status="dead_letter"}` increasing | **Warning (P1)** | Read `error_code` from `GET /api/v1/reviews/jobs/{id}/status` and follow the runbook. |
| `RevoraReviewJobStale` | `revora_review_jobs_stale_processing` > 0 for 5m | **Warning (P1)** | Expired leases are not being recovered: beat is likely down (the sweeper runs every 15s). |
| `RevoraReviewJobHeartbeatStalled` | `revora_review_job_oldest_heartbeat_age_seconds` > 120 for 5m | **Warning (P1)** | A processing job stopped heartbeating and was not recovered. Check beat and the database. |
| `RevoraReviewWorkersDying` | `revora_review_job_lease_recoveries_24h` > 10 | **Warning (P2)** | Workers are being killed mid-review (often OOM). Check worker memory limits. See [Durable Review Jobs](durable-review-jobs.md). |
| `RevoraAIBudgetCritical` | `revora_ai_budget_orgs{level="critical"}` > 0 for 15m | **Warning (P2)** | Org(s) over their monthly AI budget. Admins are already notified in-app; budgets never block reviews. See [AI Observability](ai-observability.md). |
| `RevoraAIHighErrorRate` | AI call error rate per provider > 10% (24h, ≥ 20 calls) for 30m | **Warning (P1)** | Check provider status, credentials (`error_category="auth"`) and rate limits on `/ai-usage`. |
| `RevoraAIHighFallbackRate` | `revora_ai_fallback_calls_24h` > 25% of successful AI calls for 30m | **Warning (P2)** | Primary provider is failing or circuit-open; reviews are being served by fallbacks. |
| `RevoraAILatencyP95High` | p95 of `revora_ai_call_latency_seconds` > 30s for 30m | **Warning (P2)** | Slow provider/model; consider switching the default or failover order. |
| `RevoraRateLimitSpike` | 429 response rate > 10% of total traffic | **Warning (P2)** | Inspect potential brute-force or webhook replay storms. |
| `RevoraMemoryExhaustion` | Worker memory usage > 85% for 5m | **Warning (P1)** | Restart or scale out worker pods. |

---

## 4. Structured JSON Logging Architecture

In production (`ENVIRONMENT=production`), logs are emitted in JSON format conforming to OpenTelemetry semantic conventions:

```json
{
  "timestamp": "2026-11-15T10:04:18.123Z",
  "level": "INFO",
  "logger": "revora",
  "message": "Review job completed successfully",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req-98765-abc",
  "tenant_id": "revora-org",
  "job_id": "job-112233",
  "findings_count": 3
}
```

Sensitive fields (`password`, `token`, `secret`, `authorization`, `api_key`) are systematically sanitized and redacted at the logging adapter layer.
