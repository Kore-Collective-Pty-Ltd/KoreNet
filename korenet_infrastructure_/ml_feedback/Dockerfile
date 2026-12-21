# KoreNet ML/AI Feedback Loop  -  scheduled ingestion + evaluation job
#
# Tag convention: korenetsacr.azurecr.io/ml-feedback-loop:7.7.7
#
# Runtime: Python 3.11-slim, runs as non-root (uid 10001), one-shot CronJob
# entrypoint (`python -m korenet_infrastructure.ml_feedback`). All config and
# secrets sourced from k8s secrets / configmap + Azure Workload Identity.

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --system --gid 10001 korenet \
 && useradd --system --uid 10001 --gid korenet --home /app --shell /usr/sbin/nologin korenet

WORKDIR /app

# Runtime deps: Service Bus ingestion, OneLake staging, Foundry eval REST,
# Workload Identity, and Parquet output.
RUN pip install --no-cache-dir \
        "azure-identity>=1.16,<2" \
        "azure-servicebus>=7.12,<8" \
        "azure-storage-file-datalake>=12.14,<13" \
        "httpx>=0.27,<0.29" \
        "pyarrow>=15,<19"

# Copy only the feedback package (and the namespace __init__).
RUN mkdir -p /app/korenet_infrastructure/ml_feedback
COPY korenet_infrastructure/ml_feedback /app/korenet_infrastructure/ml_feedback
RUN touch /app/korenet_infrastructure/__init__.py

USER korenet

# One-shot: ingest -> curate -> stage -> evaluate -> gate -> publish, then exit.
ENTRYPOINT ["python", "-m", "korenet_infrastructure.ml_feedback"]
