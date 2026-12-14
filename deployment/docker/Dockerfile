# syntax=docker/dockerfile:1.7
# ----------------------------------------------------------------------------
# Enterprise Digital Twin & Decision Intelligence Platform — production image.
# Multi-stage, deterministic, non-root, minimal runtime surface.
# ----------------------------------------------------------------------------

# ---- Stage 1: builder ------------------------------------------------------
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# The API has a separate, pinned runtime dependency closure.
COPY requirements-api.txt ./requirements-api.txt
RUN pip install --prefix=/install -r requirements-api.txt

# ---- Stage 2: runtime ------------------------------------------------------
FROM python:3.12-slim AS runtime

# OCI metadata.
LABEL org.opencontainers.image.title="enterprise-digital-twin" \
      org.opencontainers.image.description="Enterprise Digital Twin & Decision Intelligence Platform" \
      org.opencontainers.image.licenses="Proprietary" \
      org.opencontainers.image.source="https://example.com/enterprise-digital-twin"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/src:/app/scripts \
    APP_ENV=production \
    APP_PORT=8080

# Create an unprivileged user and group.
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app

# Copy the installed dependency tree from the builder stage.
COPY --from=builder /install /usr/local

# Copy application code with deterministic ownership.
COPY --chown=app:app src/ ./src/
COPY --chown=app:app scripts/ ./scripts/
COPY --chown=app:app configs/ ./configs/
COPY --chown=app:app deployment/scripts/ ./deployment/scripts/
COPY --chown=app:app deployment/docker/entrypoint.sh /usr/local/bin/entrypoint.sh

RUN chmod +x /usr/local/bin/entrypoint.sh

# Drop privileges.
USER app:app

EXPOSE 8080

# Container-level health check uses the deterministic health checker.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python /app/deployment/scripts/health_check.py --root /app --quiet --endpoint "${HEALTH_ENDPOINT:-http://127.0.0.1:${APP_PORT}/health}"

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["serve"]