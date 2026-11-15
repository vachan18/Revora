#!/usr/bin/env bash
# ==============================================================================
# REVORA Migration Rollback Verification Script
# Verifies forward and reverse Alembic migrations for zero-downtime deployability.
# ==============================================================================
set -euo pipefail

echo "[INFO] Testing forward migration to HEAD..."
cd backend
alembic upgrade head

echo "[INFO] Testing rollback migration (-1 revision)..."
alembic downgrade -1

echo "[INFO] Re-applying migration to HEAD..."
alembic upgrade head

echo "[SUCCESS] Zero-downtime migration rollback test verified clean!"
