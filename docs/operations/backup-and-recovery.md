# Operational Backup & Disaster Recovery Architecture

## 1. Scope & Objective

This document defines REVORA's database and state persistence backup automation, retention policies, cryptographic verification, and disaster recovery procedures for production environments.

---

## 2. Backup Architecture & Automation

### Backup Types & Cadence
- **Full Database Snapshots**: Automated nightly snapshot at `02:00 UTC` via `pg_dump` with gzip compression.
- **Continuous WAL Archiving**: Point-in-Time Recovery (PITR) with write-ahead log archiving to remote S3/GCS object storage with 7-day retention.
- **Pre-Migration Automated Backups**: Fast snapshot executed before applying any Alembic schema migration.

### Script Automation
- `infrastructure/scripts/backup-db.sh`:
  - Executes `pg_dump -Fc` (custom archive format) or SQLite snapshot backup.
  - Generates SHA256 cryptographic checksums (`backup_*.sql.gz.sha256`) for tamper detection.
  - Applies retention cleanup (deleting archives older than retention window, default 30 days).
  - Emits structured exit codes and logs for alert integration.

---

## 3. Cryptographic Verification & Integrity Checks

Every backup artifact is accompanied by a SHA256 checksum:
```bash
# Verify integrity prior to restoration
sha256sum -c "revora_backup_20261115_020000.sql.gz.sha256"
```
Mismatches trigger immediate incident alert and abort restoration attempts.

---

## 4. Automated Recovery & Restoration Verification

REVORA enforces regular non-production restoration testing to guarantee backup viability.

### Non-Disruptive Scratch Recovery (`backup-restore-test.sh`)
- Automated weekly test restores the latest production backup snapshot into an ephemeral, isolated database container or temporary schema.
- Runs verification queries:
  - Table counts and schema conformity.
  - Foreign key integrity verification.
  - Sample record accessibility across `users`, `organizations`, `repositories`, `reviews`, `findings`.
- Drops the temporary scratch database upon completion.
- Emits pass/fail status to the monitoring system.

### Migration Rollback Verification (`migration-rollback-test.sh`)
- Pre-deployment validation test:
  1. Applies `alembic upgrade head`.
  2. Executes smoke tests.
  3. Executes `alembic downgrade -1`.
  4. Re-applies `alembic upgrade head`.
- Guarantees bidirectional migration integrity and rollback safety.

---

## 5. Recovery Time & Point Objectives (RTO / RPO)

| Metric | Target Objective | Strategy |
|---|---|---|
| **Recovery Point Objective (RPO)** | `< 15 minutes` | WAL continuous archiving + streaming replication. |
| **Recovery Time Objective (RTO)** | `< 30 minutes` | Automated containerized restore from verified snapshot + WAL replay. |
| **High Availability Failover** | `< 60 seconds` | Cloud-managed PostgreSQL Multi-AZ automated failover. |

---

## 6. Disaster Recovery Runbook Summary

In case of catastrophic infrastructure loss:
1. **Declare Incident**: Page the on-call Site Reliability Engineer and release manager.
2. **Provision Target Infrastructure**: Spin up clean Docker Compose or Kubernetes cluster using `infrastructure/docker-compose.prod.example.yml`.
3. **Download Latest Snapshot**: Fetch the most recent verified backup and `.sha256` checksum from cold object storage.
4. **Validate Checksum**: Run `sha256sum -c`.
5. **Execute Restore**:
   ```bash
   pg_restore -h "$PROD_DB_HOST" -U "$PROD_DB_USER" -d "$PROD_DB_NAME" -v -c "backup_file.dump"
   ```
6. **Run Health & Smoke Checks**: Probe `/api/v1/health` and verify recent review jobs.
7. **DNS Switchover**: Update traffic ingress / load balancer to new endpoint.
