# ==============================================================================
# REVORA Backend Dockerfile
# Multi-stage production build for Python 3.15 FastAPI application
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Build virtual environment and wheel dependencies
# ------------------------------------------------------------------------------
FROM python:3.15-slim AS builder

WORKDIR /build

# Install system compilation dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create dedicated virtual environment. uv installs into it, so pip is never seeded:
# pip vendors msgpack and declares it in its SBOM, which container scans then flag (#204).
RUN python -m venv --without-pip /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install uv (pinned) and sync the exact locked, production-only dependency set.
# The application source is copied into the runtime image separately, so the
# project itself is not installed into the virtual environment.
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

# ------------------------------------------------------------------------------
# Stage 2: Minimal runtime image
# ------------------------------------------------------------------------------
FROM python:3.15-slim AS runner

# Create non-privileged service user and group
RUN groupadd -g 10001 revora && \
    useradd -u 10001 -g revora -s /bin/sh -d /app revora

# Install runtime curl for health checks and libpq, applying security upgrades
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends \
    curl \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Remove packaging tools the runtime never uses: setuptools, ensurepip and pip.
# pip vendors third-party code (e.g. msgpack) that container scans report as vulnerable (#204).
RUN python3 -m pip uninstall -y setuptools 2>/dev/null || true && \
    rm -rf /usr/local/lib/python*/ensurepip \
           /usr/local/lib/python*/site-packages/setuptools* \
           /usr/local/lib/python*/site-packages/pip \
           /usr/local/lib/python*/site-packages/pip-*.dist-info \
           /usr/local/bin/pip /usr/local/bin/pip3 /usr/local/bin/pip3.* \
           /usr/lib/python*/dist-packages/setuptools* \
           /root/.cache

WORKDIR /app

# Copy virtualenv from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Remove any lingering setuptools from copied virtualenv
RUN rm -rf /opt/venv/lib/python*/site-packages/setuptools*
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ENVIRONMENT=uat \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000

# Copy application code, scripts, and database migration files
COPY --chown=revora:revora app/ /app/app/
COPY --chown=revora:revora scripts/ /app/scripts/
COPY --chown=revora:revora alembic/ /app/alembic/
COPY --chown=revora:revora alembic.ini /app/alembic.ini

# Ensure entrypoint is executable
RUN chmod +x /app/scripts/entrypoint.sh

# Switch to non-root user
USER revora

EXPOSE 8000

# Health check probe against liveness endpoint
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health/live || exit 1

ENTRYPOINT ["/app/scripts/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
