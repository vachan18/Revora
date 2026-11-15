#!/bin/bash
# ==============================================================================
# REVORA UAT Deployment Orchestration Script
# Cycle 1: Automated Staging Environment Deployment & Verification
# ==============================================================================
set -euo pipefail

ENV_FILE="${1:-.env.uat}"
COMPOSE_FILE="infrastructure/docker-compose.uat.yml"

echo "======================================================================"
echo " Starting REVORA UAT Deployment"
echo " Configuration file: ${ENV_FILE}"
echo " Compose file:       ${COMPOSE_FILE}"
echo " Timestamp:          $(date -u +"%Y-%m-%dT%H:%M:%SZ")"
echo "======================================================================"

# 1. Pre-flight Environment Secret Verification
if [ ! -f "${ENV_FILE}" ]; then
    echo "ERROR: Environment configuration file '${ENV_FILE}' not found."
    echo "Please create '${ENV_FILE}' with required secrets (see docs/deployment/environment-configuration.md)."
    exit 1
fi

echo "[1/5] Validating required environment secrets in ${ENV_FILE}..."
source "${ENV_FILE}"

REQUIRED_VARS=(
    "UAT_POSTGRES_PASSWORD"
    "UAT_REDIS_PASSWORD"
    "UAT_SECRET_KEY"
)

for VAR in "${REQUIRED_VARS[@]}"; do
    if [ -z "${!VAR:-}" ]; then
        echo "ERROR: Required environment variable '${VAR}' is missing or empty in ${ENV_FILE}."
        exit 1
    fi
done
echo "  ✓ Required environment secrets validated."

# 2. Check Docker availability
echo "[2/5] Checking Docker and Docker Compose availability..."
if ! command -v docker &> /dev/null; then
    echo "ERROR: 'docker' CLI is not installed or not in PATH."
    exit 1
fi

if ! docker compose version &> /dev/null; then
    echo "ERROR: 'docker compose' plugin is not available."
    exit 1
fi
echo "  ✓ Docker engine and compose verified: $(docker --version)"

# 3. Build & Pull Container Images
echo "[3/5] Building and updating container images..."
docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" pull --ignore-pull-failures || true
docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" build
echo "  ✓ Container build completed."

# 4. Deploy Services
echo "[4/5] Launching UAT services..."
docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" up -d --remove-orphans
echo "  ✓ Services launched. Waiting for container health probes..."

# Wait for healthy services
MAX_WAIT=90
ELAPSED=0
HEALTHY=false

while [ $ELAPSED -lt $MAX_WAIT ]; do
    UNHEALTHY_COUNT=$(docker compose -f "${COMPOSE_FILE}" ps --filter "health=unhealthy" -q | wc -l)
    STARTING_COUNT=$(docker compose -f "${COMPOSE_FILE}" ps --filter "health=starting" -q | wc -l)

    if [ "$UNHEALTHY_COUNT" -eq 0 ] && [ "$STARTING_COUNT" -eq 0 ]; then
        HEALTHY=true
        break
    fi

    echo "  ...waiting for services to reach healthy state (${ELAPSED}s/${MAX_WAIT}s)"
    sleep 5
    ELAPSED=$((ELAPSED + 5))
done

if [ "$HEALTHY" = true ]; then
    echo "  ✓ All UAT containers report healthy."
else
    echo "WARNING: Some containers did not report healthy within ${MAX_WAIT}s. Current status:"
    docker compose -f "${COMPOSE_FILE}" ps
fi

# 5. Execute Post-Deployment Smoke Verification
echo "[5/5] Running post-deployment smoke tests..."
TARGET_URL="${UAT_FRONTEND_URL:-http://localhost}"
python3 infrastructure/scripts/smoke-test-uat.py --target "${TARGET_URL}"

echo "======================================================================"
echo " REVORA UAT Deployment & Verification Completed Successfully!"
echo " Ingress: ${TARGET_URL}"
echo "======================================================================"
