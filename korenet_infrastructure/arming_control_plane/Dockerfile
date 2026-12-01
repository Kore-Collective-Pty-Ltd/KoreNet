# KoreNet Arming Control Plane
#
# Tag convention: korenetsacr.azurecr.io/arming-control-plane:7.7.7
#
# Runtime: Python 3.11-slim, runs as non-root, FastAPI behind uvicorn,
# bound to 0.0.0.0:8080.  All env config sourced from k8s secrets +
# Azure Key Vault CSI mounts.

FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --system --gid 10001 korenet \
 && useradd --system --uid 10001 --gid korenet --home /app --shell /usr/sbin/nologin korenet

# Microsoft ODBC Driver 18 for SQL Server (pyodbc runtime dependency).
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
 && curl -fsSL https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb -o /tmp/packages-microsoft-prod.deb \
 && dpkg -i /tmp/packages-microsoft-prod.deb \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \
 && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb

WORKDIR /app

# Install runtime deps directly — small set, no requirements.txt indirection.
RUN pip install --no-cache-dir \
        "fastapi>=0.109,<0.150" \
        "uvicorn[standard]>=0.27,<0.50" \
        "pydantic>=2.5,<3" \
        "pyodbc>=5.0,<6" \
        "azure-identity>=1.16,<2"

# Copy the arming control plane and the minimal fail-closed evidence dependencies.
COPY korenet_infrastructure/arming_control_plane /app/korenet_infrastructure/arming_control_plane
RUN mkdir -p /app/korenet_infrastructure/arming /app/korenet_infrastructure/sovereign /app/korenet_infrastructure/persistence
COPY korenet_infrastructure/persistence/__init__.py /app/korenet_infrastructure/persistence/__init__.py
COPY korenet_infrastructure/persistence/sql_database.py /app/korenet_infrastructure/persistence/sql_database.py
COPY korenet_infrastructure/persistence/sync_ledger_schema.py /app/korenet_infrastructure/persistence/sync_ledger_schema.py
COPY korenet_infrastructure/arming/__init__.py /app/korenet_infrastructure/arming/__init__.py
COPY korenet_infrastructure/arming/sentinel_gbcc_arming_orchestrator.py /app/korenet_infrastructure/arming/sentinel_gbcc_arming_orchestrator.py
COPY korenet_infrastructure/sovereign/_evidence.py /app/korenet_infrastructure/sovereign/_evidence.py
RUN touch /app/korenet_infrastructure/__init__.py /app/korenet_infrastructure/sovereign/__init__.py

USER korenet

EXPOSE 8080

# Lazy app build: the module exposes ``create_app``; we use the
# uvicorn factory pattern so that env-var validation happens at boot.
CMD ["uvicorn", \
     "korenet_infrastructure.arming_control_plane.app:create_app", \
     "--factory", \
     "--host", "0.0.0.0", \
     "--port", "8080", \
     "--workers", "1", \
     "--no-access-log"]
