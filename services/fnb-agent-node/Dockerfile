# KoreNet FNB Agent.Node — KoreNet-side member of the bank-rail node fleet.
#
# Build context is THIS directory, not services/ — the parent holds ~47k files
# and silently stalls the Windows ACR client while packing (exit 0, no run).
#   cd services/fnb-agent-node
#   az acr build --registry korenetsacr --image fnb-agent-node:TAG --file Dockerfile .
FROM python:3.11-slim-trixie
WORKDIR /app

RUN apt-get update \
     && apt-get upgrade -y --no-install-recommends \
     && apt-get install -y --no-install-recommends curl ca-certificates unixodbc libgssapi-krb5-2 \
     && curl -fsSL https://packages.microsoft.com/config/debian/13/packages-microsoft-prod.deb -o /tmp/packages-microsoft-prod.deb \
     && dpkg -i /tmp/packages-microsoft-prod.deb \
     && rm /tmp/packages-microsoft-prod.deb \
     && apt-get update \
     && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
     && rm -rf /var/lib/apt/lists/*

# Plain-ASCII pip output; unicode spinners crash the Windows az acr build client.
ENV PIP_PROGRESS_BAR=off PIP_NO_COLOR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
     && pip uninstall -y setuptools wheel \
     && pip check \
     && pip uninstall -y pip \
     && rm -rf /usr/local/lib/python3.11/ensurepip

ARG CACHEBUST=0
COPY config.py states.py probe.py schemas.py eventbus.py sqlserver.py shadow_ledger.py \
     handshake.py readiness.py rtn.py sync_worker.py app.py /app/

RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080

# Two workers: the readiness evaluation performs blocking TLS/TCP probes, so a
# single worker would block liveness while the bank is slow to answer.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
