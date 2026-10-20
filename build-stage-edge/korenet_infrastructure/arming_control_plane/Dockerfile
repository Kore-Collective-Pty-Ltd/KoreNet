# KoreNet Arming Control Plane
#
# Tag convention: korenetsacr.azurecr.io/arming-control-plane:7.7.7
#
# Runtime: Python 3.11-slim, runs as non-root, FastAPI behind uvicorn,
# bound to 0.0.0.0:8080.  All env config sourced from k8s secrets +
# Azure Key Vault CSI mounts.

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --system --gid 10001 korenet \
 && useradd --system --uid 10001 --gid korenet --home /app --shell /usr/sbin/nologin korenet

WORKDIR /app

# Install runtime deps directly — small set, no requirements.txt indirection.
RUN pip install --no-cache-dir \
        "fastapi>=0.109,<0.150" \
        "uvicorn[standard]>=0.27,<0.50" \
        "pydantic>=2.5,<3" \
        "psycopg[binary]>=3.1,<4"

# Copy the arming control plane and the minimal fail-closed evidence dependencies.
COPY korenet_infrastructure/arming_control_plane /app/korenet_infrastructure/arming_control_plane
RUN mkdir -p /app/korenet_infrastructure/arming /app/korenet_infrastructure/sovereign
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
