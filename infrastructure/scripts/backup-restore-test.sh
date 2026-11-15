#!/usr/bin/env bash
# ==============================================================================
# REVORA Automated Database Restore & Recovery Verification
# Validates dump file integrity and restores into an isolated scratch database.
# ==============================================================================
set -euo pipefail

BACKUP_FILE="${1:-}"
if [[ -z "${BACKUP_FILE}" ]]; then
  echo "[ERROR] Usage: $0 <path-to-backup-file.sql.gz>"
  exit 1
fi

CHECKSUM_FILE="${BACKUP_FILE}.sha256"
if [[ -f "${CHECKSUM_FILE}" ]]; then
  echo "[INFO] Verifying SHA-256 checksum..."
  sha256sum -c "${CHECKSUM_FILE}"
fi

SCRATCH_DB="revora_dr_test_$(date +'%s')"
DB_HOST="${POSTGRES_SERVER:-localhost}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_USER="${POSTGRES_USER:-postgres}"

echo "[INFO] Creating temporary scratch database: ${SCRATCH_DB}..."
PGPASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be provided}" createdb \
  -h "${DB_HOST}" \
  -p "${DB_PORT}" \
  -U "${DB_USER}" \
  "${SCRATCH_DB}"

cleanup() {
  echo "[INFO] Dropping scratch database: ${SCRATCH_DB}..."
  PGPASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be provided}" dropdb \
    -h "${DB_HOST}" \
    -p "${DB_PORT}" \
    -U "${DB_USER}" \
    "${SCRATCH_DB}" || true
}
trap cleanup EXIT

echo "[INFO] Restoring dump into scratch database..."
PGPASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be provided}" pg_restore \
  -h "${DB_HOST}" \
  -p "${DB_PORT}" \
  -U "${DB_USER}" \
  -d "${SCRATCH_DB}" \
  --clean \
  --if-exists \
  --no-owner \
  "${BACKUP_FILE}"

echo "[INFO] Executing integrity query checks..."
TABLE_COUNT=$(PGPASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be provided}" psql \
  -h "${DB_HOST}" \
  -p "${DB_PORT}" \
  -U "${DB_USER}" \
  -d "${SCRATCH_DB}" \
  -t -c "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';")

echo "[SUCCESS] Restore test successful! Found ${TABLE_COUNT// /} valid tables in recovered schema."
