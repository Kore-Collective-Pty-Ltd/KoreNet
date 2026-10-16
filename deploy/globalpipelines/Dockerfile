FROM python:3.12-slim AS dependencies

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential unixodbc-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GLOBALPIPELINES_LIVE_EFFECT=false \
    SOVEREIGN_ORCHESTRATOR_CYCLE_S=60

# Microsoft ODBC Driver 18 — required by pyodbc for Azure SQL persistence
# (PostgreSQL retired; canonical store is korenet-sql-san-prod).
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates gnupg \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --batch --yes --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc libgssapi-krb5-2 \
    && apt-get purge -y curl gnupg \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates gnupg unixodbc \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc \
        | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" \
        > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && apt-get purge -y curl gnupg \
    && apt-get autoremove -y --purge \
    && rm -rf /var/lib/apt/lists/*

COPY --from=dependencies /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=dependencies /usr/local/bin /usr/local/bin
COPY korenet_infrastructure/ /app/korenet_infrastructure/
COPY korenet_mtls_config.py /app/korenet_mtls_config.py
COPY config/pipeline-project-domain-map.yaml /app/config/pipeline-project-domain-map.yaml
COPY config/pipeline-project-m365.json /app/config/pipeline-project-m365.json
COPY config/releases/korebank-uma-kma-korechain-payroll.v1.yaml /app/config/releases/korebank-uma-kma-korechain-payroll.v1.yaml
COPY config/fleet/omegafinal-observed-software-inventory.v1.json /app/config/fleet/omegafinal-observed-software-inventory.v1.json
COPY services/shared/omegafinal_product_fabric.v1.json /app/services/shared/omegafinal_product_fabric.v1.json
COPY config/treasury/pipeline-project-treasury.proposal.yaml /app/config/treasury/pipeline-project-treasury.proposal.yaml
COPY config/treasury/treasury-accounts-global.yaml /app/config/treasury/treasury-accounts-global.yaml
COPY artifacts/virtual_card_readiness/2026-05/emergency_payroll_virtual_cards_attestation_payload.json /app/artifacts/virtual_card_readiness/2026-05/emergency_payroll_virtual_cards_attestation_payload.json

RUN groupadd --gid 1000 korenet \
    && useradd --uid 1000 --gid korenet --home-dir /app --shell /usr/sbin/nologin korenet \
    && chown -R korenet:korenet /app

USER 1000:1000

EXPOSE 8080

CMD ["uvicorn", "korenet_infrastructure.orchestration.globalpipelines_service:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--log-level", "info"]
