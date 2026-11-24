# KoreNet finalisation orchestrator — ecosystem convergence loop.
# Build context is services/ (canonical payment-truth modules live in
# services/shared — same layout as korepay/korebank-ledger).
#   cd services
#   az acr build --registry korenetsacr --image finalisation-orchestrator:TAG --file finalisation-orchestrator/Dockerfile .
FROM python:3.11-slim-trixie
WORKDIR /app

RUN apt-get update \
     && apt-get upgrade -y --no-install-recommends \
     && rm -rf /var/lib/apt/lists/*

ENV PIP_PROGRESS_BAR=off PIP_NO_COLOR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY finalisation-orchestrator/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
     && pip uninstall -y setuptools wheel \
     && pip check \
     && pip uninstall -y pip \
     && rm -rf /usr/local/lib/python3.11/ensurepip

ARG CACHEBUST=0
COPY finalisation-orchestrator/canonical.py finalisation-orchestrator/config.py \
     finalisation-orchestrator/envelope.py finalisation-orchestrator/executor_client.py \
     finalisation-orchestrator/evidence.py finalisation-orchestrator/convergence.py \
     finalisation-orchestrator/events.py finalisation-orchestrator/k8s_actions.py \
     finalisation-orchestrator/convergence-map.yaml finalisation-orchestrator/fencing.py \
     finalisation-orchestrator/app.py /app/
# Canonical payment-truth contract (single source of truth in services/shared).
COPY shared/koreid.py shared/payment_truth.py /app/

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
