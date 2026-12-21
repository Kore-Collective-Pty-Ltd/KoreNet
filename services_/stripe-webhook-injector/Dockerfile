FROM python:3.11-slim

WORKDIR /app

RUN groupadd -g 1000 appgroup && useradd -u 1000 -g appgroup -m appuser

COPY Scripts/stripe_webhook_injector_production.py /app/

RUN pip install --no-cache-dir requests azure-identity azure-keyvault-secrets

USER appuser

CMD ["python", "stripe_webhook_injector_production.py"]
