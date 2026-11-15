#!/bin/sh
set -e

echo "[REVORA ENTRYPOINT] Container initialization started..."

# Execute automated database migration if AUTO_MIGRATE is enabled
if [ "${AUTO_MIGRATE:-true}" = "true" ] || [ "${AUTO_MIGRATE:-true}" = "1" ]; then
    echo "[REVORA ENTRYPOINT] Checking database readiness..."
    python /app/scripts/wait_for_db.py || {
        echo "[REVORA ENTRYPOINT] ERROR: Database failed readiness check."
        exit 1
    }
    echo "[REVORA ENTRYPOINT] Database is ready. Executing alembic upgrade head..."
    alembic upgrade head
    echo "[REVORA ENTRYPOINT] Database migrations successfully applied."
else
    echo "[REVORA ENTRYPOINT] Skipping automated migrations (AUTO_MIGRATE=${AUTO_MIGRATE:-false})."
fi

echo "[REVORA ENTRYPOINT] Executing service command: $@"
exec "$@"
