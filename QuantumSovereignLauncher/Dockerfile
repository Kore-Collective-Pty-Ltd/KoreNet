FROM python:3.11-slim AS base
LABEL version="7.7.7" \
      org.opencontainers.image.title="QuantumSovereignLauncher" \
      org.opencontainers.image.vendor="Kore Collective (Pty) Ltd"

WORKDIR /app

RUN adduser --disabled-password --gecos "" --uid 1000 launcher && \
    mkdir -p /tmp/launcher && chown launcher:launcher /tmp/launcher

COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

COPY launcher/ ./launcher/
COPY boot-sequence.yaml ./boot-sequence.yaml

USER launcher

ENV PYTHONUNBUFFERED=1
ENV ASPNETCORE_ENVIRONMENT=Production

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import httpx; r=httpx.get('http://localhost:8080/health/live'); exit(0 if r.status_code==200 else 1)"

ENTRYPOINT ["python", "-m", "uvicorn", "launcher.api:app", "--host", "0.0.0.0", "--port", "8080"]
