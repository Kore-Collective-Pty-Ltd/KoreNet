# KoreNet finalisation orchestrator — ecosystem convergence loop.
# Build context is THIS directory, not services/.
#   cd services/finalisation-orchestrator
#   az acr build --registry korenetsacr --image finalisation-orchestrator:TAG --file Dockerfile .
FROM python:3.11-slim-trixie
WORKDIR /app

RUN apt-get update \
     && apt-get upgrade -y --no-install-recommends \
     && rm -rf /var/lib/apt/lists/*

ENV PIP_PROGRESS_BAR=off PIP_NO_COLOR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
     && pip uninstall -y setuptools wheel \
     && pip check \
     && pip uninstall -y pip \
     && rm -rf /usr/local/lib/python3.11/ensurepip

ARG CACHEBUST=0
COPY canonical.py config.py envelope.py executor_client.py evidence.py \
     convergence.py events.py k8s_actions.py convergence-map.yaml fencing.py app.py /app/

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
