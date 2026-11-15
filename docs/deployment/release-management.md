# Release Management & Promotion Lifecycle (DEV → UAT → PROD)

## 1. Executive Summary

REVORA enforces a controlled promotion pipeline guaranteeing zero untested code reaches production environments. The promotion lifecycle consists of three isolated environments:
1. **Development (DEV)**: Rapid iteration, local verification, and feature branch testing.
2. **User Acceptance Testing (UAT)**: Realistic staging environment with real database schemas, sanitized dataset simulations, and end-to-end integration tests.
3. **Production (PROD)**: Hardened, highly available, multi-tenant production environment gated by manual authorized approvals.

---

## 2. Promotion Pipeline & Gating Gates

```
  [ Feature Branch ]
          │  git push
          ▼
   ┌─────────────┐
   │ CI Gate DEV │ ──► Unit tests (160 tests), Vitest (13 tests), ESLint (0 errors), Build
   └─────────────┘
          │  PR Approval & Merge into main
          ▼
   ┌─────────────┐
   │ UAT Deploy  │ ──► Automated deployment to UAT environment
   └─────────────┘
          │
          ▼
   ┌─────────────┐
   │ UAT E2E Gate│ ──► Playwright Browser E2E, Load Benchmarks, Security Regressions
   └─────────────┘
          │
          ▼
   ┌─────────────┐
   │ Manual Gate │ ──► Explicit User/SRE Approval required (PROD Deployment Guard)
   └─────────────┘
          │
          ▼
   ┌─────────────┐
   │ PROD Deploy │ ──► Zero-downtime rolling deployment, automated health checks
   └─────────────┘
```

### Environment Security & Isolation Rules

| Parameter | DEV | UAT | PROD |
|---|---|---|---|
| **Host Domain** | `localhost:5173` | `uat.revora.dev` | `app.revora.com` |
| **Database** | SQLite / Local Postgres | Isolated Cloud Postgres | Multi-AZ Cloud Postgres (Encrypted) |
| **Secrets Engine** | Dev defaults allowed | Environment Variables (Non-default) | HashiCorp Vault / AWS Secrets Manager |
| **Secret Entropy Gate** | Warning | **Fails Startup** if weak/default | **Fails Startup** if weak/default |
| **Celery Workers** | In-process optional | 2 Dedicated workers | Scaled worker cluster (Min 4) |
| **Redis Cache** | Local fallback allowed | Redis Cluster / Redis Sentinel | Redis Enterprise / AWS ElastiCache |

---

## 3. Production Deployment Gate Policy

1. **Explicit Approval Only**: Under no circumstances does CI or an autonomous agent push or deploy directly to PROD.
2. **Artifact Consistency**: The Docker image tested and certified in UAT (`ghcr.io/vachan18/revora-backend:sha-<commit>`) is the exact immutable artifact promoted to PROD. Re-building code between UAT and PROD is prohibited.
3. **Database Migration Dry-Run**: Schema migrations are validated via `migration-rollback-test.sh` on scratch instances before running against production databases.
4. **Zero-Downtime Rollout**: Production deployments use rolling updates or Blue/Green traffic shifting:
   - Max Unavailable: 0
   - Max Surge: 1
   - Traffic routed only after readiness probe `/api/v1/health/ready` returns `200 OK`.

---

## 4. Rollback Runbook & Procedures

In the event of post-deployment anomalies (error rate > 0.5% or readiness probe failures):
1. **Automated Traffic Abort**: If health checks fail during rolling update, Kubernetes / ECS automatically halts rollout and keeps existing pods online.
2. **Instant Image Rollback**:
   ```bash
   kubectl rollout undo deployment/revora-backend -n revora-prod
   ```
3. **Database Schema Rollback**:
   If a migration was applied and is backward-incompatible:
   ```bash
   alembic downgrade -1
   ```
   *(Note: Forward-compatible, additive schema migrations are mandated by REVORA engineering policy to avoid database locks during rollback).*
