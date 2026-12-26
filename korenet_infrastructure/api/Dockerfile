# KoreNet Infrastructure FastAPI service
#
# Serves every route defined in korenet_infrastructure/api/app.py (9,029 routes
# across ~521 top-level prefixes) on cluster-internal port 8000. The .NET
# gateway (KoreNet.API) forwards /api/*, /dashboard/*, /docs/*, /redoc/* and
# /openapi.json to this service via YARP so every FastAPI endpoint is
# reachable on https://api.korenet.cloud without nginx changes.
#
# Build:
#   docker build -f korenet_infrastructure/api/Dockerfile \
#     -t korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:7.7.7 .
#
# Run (local):
#   docker run --rm -p 8000:8000 \
#     korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:7.7.7

FROM python:3.11-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_PROGRESS_BAR=off

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl ca-certificates gnupg \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \
    && rm -rf /var/lib/apt/lists/*

COPY korenet_infrastructure/api/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY korenet_infrastructure/ /app/korenet_infrastructure/
COPY services/shared/ /app/services/shared/
COPY api/ /app/api/
COPY config/ /app/config/
COPY governance/ /app/governance/
COPY settlement_roots/ /app/settlement_roots/
COPY unified_settlement/ /app/unified_settlement/
COPY symbolic/ /app/symbolic/
COPY korenet_mtls_config.py /app/korenet_mtls_config.py
# External FastAPI router modules loaded by app.py via _EXTERNAL_FASTAPI_DIR
# (/app/api/fastapi). Without this the app's curated router list
# (settlement/escrow/transaction/crm/…) warn-and-skip at boot. The money-movement
# endpoints are fail-closed (LICK + PNR preflight + real KoreChain/escrow-deploy);
# they refuse 503 unless the backing services are deliberately configured.
COPY api/fastapi/ /app/api/fastapi/

RUN addgroup --system --gid 1001 fastapi \
    && adduser --system --uid 1001 --ingroup fastapi fastapi \
    && chown -R fastapi:fastapi /app
USER fastapi

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -fsS http://localhost:8000/api/v1/health || exit 1

CMD ["uvicorn", "korenet_infrastructure.api.app:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "2", \
     "--proxy-headers", \
     "--forwarded-allow-ips", "*"]
