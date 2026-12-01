# KoreNet API — Production Dockerfile
# Multi-stage build for minimal image size

FROM python:3.12-slim AS base

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# System dependencies required by reportlab (PDF generation) plus the
# Microsoft ODBC 18 driver used by the Azure SQL persistence layer
# (KoreNetSqlDatabase / pyodbc).
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libpq-dev gcc curl gnupg unixodbc-dev && \
    curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg && \
    echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list && \
    apt-get update && \
    ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 && \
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
# Portal ecosystem omega777 shared libs imported by
# korenet_infrastructure/services/portal_ecosystem_orchestrator.py via the
# <root>/services/shared sys.path entry (portal_ecosystem_orchestrator.py,
# portal_sovereign_profile.py). Without these the API import chain raises
# ModuleNotFoundError at create_app() and the pod crash-loops.
COPY services/shared/ /app/services/shared/
COPY assets/ /app/assets/
COPY config/releases/ /app/config/releases/
COPY config/evidence/ /app/config/evidence/
COPY config/fleet/ /app/config/fleet/
COPY pyproject.toml /app/pyproject.toml

# Create non-root user
RUN groupadd -r korenet && useradd -r -g korenet -d /app -s /sbin/nologin korenet && \
    mkdir -p /app/paypack_output /app/docs_output /app/bank_docs_output /app/logs /app/Scripts && \
    chown -R korenet:korenet /app

USER korenet

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

EXPOSE 8000

# Run with uvicorn — single worker by default (in-process WS broadcast).
# When KORENET_REDIS_URL points to Azure Cache for Redis, override to
# --workers 4 for horizontal scaling with cross-worker WS broadcast.
CMD ["uvicorn", "korenet_infrastructure.api.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--log-level", "info"]
