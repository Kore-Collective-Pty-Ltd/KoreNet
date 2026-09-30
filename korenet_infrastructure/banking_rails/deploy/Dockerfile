# KoreNet Bank Ledger / Settlement Puller  -  scheduled all-banks ingestion job
#
# Tag convention: korenetsacr.azurecr.io/bank-ledger-puller:7.7.7
#
# Runtime: Python 3.11-slim, non-root (uid 10001), one-shot CronJob entrypoint
# (`python -m korenet_infrastructure.banking_rails.ledger_puller`). Pulls bank
# statements for every configured BIC and ingests ledger/settlement events in
# parallel. Config + secrets via configmap/secret + Azure Workload Identity.

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_PROGRESS_BAR=off \
    PIP_NO_COLOR=1

RUN groupadd --system --gid 10001 korenet \
 && useradd --system --uid 10001 --gid korenet --home /app --shell /usr/sbin/nologin korenet

WORKDIR /app

# Runtime deps: Service Bus publish (event bus), HTTP for connector retrieval,
# Workload Identity. fastapi is required because the shared
# korenet_infrastructure.middleware package __init__ imports auth_middleware,
# which has a top-level fastapi import; without it the event bus publish chain
# fails to import and events are fail-gated off.
RUN pip install --no-cache-dir \
        "azure-identity>=1.16,<2" \
        "azure-servicebus>=7.12,<8" \
        "fastapi>=0.110,<1" \
        "httpx>=0.27,<0.29" \
        "requests>=2.31,<3" \
        "paramiko>=3.4,<4" \
        "psycopg2-binary>=2.9,<3" \
        "defusedxml>=0.7,<1"

# The puller needs the banking_rails package and its in-repo imports
# (middleware/event bus, etc.). Built with the korenet_infrastructure folder as
# the build context, so the context root IS the package contents.
COPY . /app/korenet_infrastructure

USER korenet

ENTRYPOINT ["python", "-m", "korenet_infrastructure.banking_rails.ledger_puller"]
