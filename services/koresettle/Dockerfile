# Build context is the services/ directory so the shared doctrine modules
# (services/shared) and this service (services/koresettle) are both available:
#   az acr build --registry korenetsacr --image koresettle:TAG --file services/koresettle/Dockerfile services
FROM python:3.11-slim-bookworm
# (bookworm pin: trixie sqv rejects the Microsoft repo SHA1 cert signature — repo convention)
WORKDIR /app
# Microsoft ODBC Driver 18 for SQL Server - required by pyodbc for the durable
# UETR tenant store (same pattern as services/crm-portal). Single-line RUN to
# keep the layer simple.
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates unixodbc && curl -fsSLo /tmp/packages-microsoft-prod.deb https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb && dpkg -i /tmp/packages-microsoft-prod.deb && apt-get update && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 && rm /tmp/packages-microsoft-prod.deb && rm -rf /var/lib/apt/lists/*
COPY koresettle/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Cache-bust: ACR Tasks caches the COPY layer; bump CACHEBUST (--build-arg) to
# force the doctrine modules to re-copy when their contents change.
ARG CACHEBUST=0
# Canonical shared modules (single source of truth in services/shared).
COPY shared/quest_security.py shared/koreid.py shared/netting.py shared/settlement_modernization.py shared/kore_financial_pipeline.py shared/kore_pipeline_integration.py shared/kore_pipeline_risk.py /app/
COPY koresettle/app.py koresettle/uetr_store.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
