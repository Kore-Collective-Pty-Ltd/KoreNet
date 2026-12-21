FROM python:3.11-slim AS base

# Security: run as non-root
RUN addgroup --system uvgroup && adduser --system --ingroup uvgroup uvuser

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

USER uvuser

EXPOSE 8080

# Fail-gate env vars (must be injected at runtime — DO NOT provide defaults)
ENV NO_MOCKS=true \
    NO_STUBS=true \
    PRODUCTION_MODE=true \
    BLOCKCHAIN_MODE=PRODUCTION

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
