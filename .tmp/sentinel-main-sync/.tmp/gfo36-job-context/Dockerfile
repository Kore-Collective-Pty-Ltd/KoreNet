FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl gnupg apt-transport-https && \
    curl -sL https://aka.ms/InstallAzureCLIDeb | bash && \
    rm -rf /var/lib/apt/lists/*
COPY deploy/korenet-prod/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt azure-identity azure-keyvault-secrets 2>/dev/null || \
    pip install --no-cache-dir requests psycopg2-binary azure-identity azure-keyvault-secrets prometheus-client reportlab
COPY korenet_infrastructure /app/korenet_infrastructure
COPY korenet_protocol /app/korenet_protocol
COPY Scripts /app/Scripts
COPY execute_fixlick_global_coreledger_sync.py /app/
COPY kore_lick_key_shim.py /app/
COPY deployments/sovereign_evidence/payment_prep_GFO36_20260521 /app/deployments/sovereign_evidence/payment_prep_GFO36_20260521
ENV PYTHONPATH=/app:/app/Scripts/citibank
ENV AZ_CLI=az
ENV KORENET_VERIFY_SSL=0
CMD ["python", "Scripts/citibank/run_pappas_1b_gfo36.py"]
