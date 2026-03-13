# KoreNet API — Production Dockerfile
# Multi-stage build for minimal image size

FROM python:3.12-slim AS base

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# System dependencies required by reportlab (PDF generation)
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libpq-dev gcc curl && \
    rm -rf /var/lib/apt/lists/*

# ── Dependencies stage ────────────────────────────────────────────
FROM base AS deps

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# ── Application stage ─────────────────────────────────────────────
FROM base AS runtime

COPY --from=deps /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=deps /usr/local/bin /usr/local/bin

# Copy application code
COPY korenet_infrastructure/ /app/korenet_infrastructure/
COPY tests/ /app/tests/
COPY pyproject.toml /app/pyproject.toml

# Create non-root user
RUN groupadd -r korenet && useradd -r -g korenet -d /app -s /sbin/nologin korenet && \
    mkdir -p /app/paypack_output /app/docs_output /app/logs && \
    chown -R korenet:korenet /app

USER korenet

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

EXPOSE 8000

# Run with uvicorn
# Use --workers 1 when Redis is not available (avoids state isolation).
# With KORENET_REDIS_URL set, safe to use --workers 4 for horizontal scaling.
CMD ["uvicorn", "korenet_infrastructure.api.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--log-level", "info"]
