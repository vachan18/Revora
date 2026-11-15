# Disaster Recovery & High-Availability Runbook

## 1. Overview & Emergency Contacts

This runbook specifies the step-by-step procedures for handling high-severity production incidents, database corruptions, data center outages, and disaster recovery scenarios for REVORA.

---

## 2. Emergency Escalation & Incident Levels

| Severity | Description | Response Time | Action |
|---|---|:---:|---|
| **SEV-0** | Complete service outage or data corruption | `< 15 mins` | Initiate incident command, page Lead Architect & DevOps. |
| **SEV-1** | Core feature impaired (e.g., reviews blocked, webhooks failing) | `< 30 mins` | Deploy hotfix or toggle fallback modes. |
| **SEV-2** | Non-critical degradation (e.g. export delay, elevated latency) | `< 2 hours` | Investigate during normal operations. |

---

## 3. Disaster Scenarios & Recovery Workflows

### Scenario A: Primary Database Failure or Data Corruption
1. **Freeze Ingress**: Route traffic to maintenance page or suspend worker consumers to avoid writing dirty data.
2. **Identify Recovery Point**: Inspect object storage for the latest verified snapshot:
   ```bash
   aws s3 ls s3://revora-backups-prod/nightly/
   ```
3. **Download & Verify Integrity**:
   ```bash
   aws s3 cp s3://revora-backups-prod/nightly/revora_backup_latest.sql.gz .
   aws s3 cp s3://revora-backups-prod/nightly/revora_backup_latest.sql.gz.sha256 .
   sha256sum -c revora_backup_latest.sql.gz.sha256
   ```
4. **Restore to Clean Target**:
   ```bash
   gunzip -c revora_backup_latest.sql.gz | psql -h "$NEW_DB_HOST" -U "$DB_USER" -d "$DB_NAME"
   ```
5. **Replay WAL Archives**: Apply WAL files up to the point of corruption.
6. **Re-point Connection String**: Update `DATABASE_URL` in orchestration secrets and restart backend pods.
7. **Perform Smoke Tests**: Run `python -m pytest tests/test_smoke.py`.

---

### Scenario B: Redis Broker Outage or Cache Eviction
- **Symptom**: Webhook bursts cause worker starvation or rate limiter fails.
- **Immediate Mitigation**:
  1. REVORA rate limiting automatically switches to local in-memory fallback without throwing 500 errors.
  2. If Redis container crashes, restart container:
     ```bash
     docker compose -f infrastructure/docker-compose.prod.example.yml restart redis
     ```
  3. Restart Celery worker processes to re-establish connection pool.

---

### Scenario C: AI Provider Outage (e.g. Gemini / OpenAI 503s)
- **Symptom**: Review jobs stall or fail with upstream API errors.
- **Remediation**:
  1. REVORA's Review Pipeline catches provider exceptions and records graceful partial review statuses.
  2. Switch active provider in configuration:
     Update `AI_PROVIDER=openai` (or `anthropic`), update model name, and execute rolling update.
  3. Re-queue incomplete review jobs via the admin dashboard or API.
