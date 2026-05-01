FROM python:3.11-slim AS base

RUN addgroup --system syncgroup && adduser --system --ingroup syncgroup syncuser

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY global_ledger_sync_orchestrator.py .

USER syncuser

EXPOSE 8080

ENV NO_MOCKS=true \
    NO_STUBS=true \
    PRODUCTION_MODE=true \
    BLOCKCHAIN_MODE=PRODUCTION \
    SYNC_INTERVAL_SECONDS=10

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
