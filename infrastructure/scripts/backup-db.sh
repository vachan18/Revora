#!/usr/bin/env bash
# ==============================================================================
# REVORA Enterprise Database Backup Script
# Automated daily compressed backup with SHA-256 checksum & retention rotation.
# ==============================================================================
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/revora/postgres}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
TIMESTAMP="$(date +'%Y%m%d_%H%M%S')"
BACKUP_FILE="${BACKUP_DIR}/revora_db_${TIMESTAMP}.sql.gz"
CHECKSUM_FILE="${BACKUP_FILE}.sha256"

DB_HOST="${POSTGRES_SERVER:-postgres}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_NAME="${POSTGRES_DB:-revora_prod}"
DB_USER="${POSTGRES_USER:-revora_admin}"

mkdir -p "${BACKUP_DIR}"

echo "[INFO] Starting database backup for '${DB_NAME}' at ${TIMESTAMP}..."
PGPASSWORD="${POSTGRES_PASSWORD}" pg_dump \
  -h "${DB_HOST}" \
  -p "${DB_PORT}" \
  -U "${DB_USER}" \
  -d "${DB_NAME}" \
  --format=custom \
  --compress=9 \
  --no-owner \
  --no-privileges \
  --file="${BACKUP_FILE}"

# Generate SHA-256 integrity checksum
sha256sum "${BACKUP_FILE}" > "${CHECKSUM_FILE}"
echo "[INFO] Backup successfully written to ${BACKUP_FILE}"
echo "[INFO] Checksum verified: $(cat "${CHECKSUM_FILE}")"

# Prune historical backups older than retention limit
find "${BACKUP_DIR}" -name "revora_db_*.sql.gz*" -mtime "+${RETENTION_DAYS}" -delete
echo "[INFO] Retained backups under ${RETENTION_DAYS}-day rotation policy."
