FROM python:3.12-slim-bookworm AS base

LABEL org.opencontainers.image.title="LiVinci Codex Orchestrator" \
      org.opencontainers.image.version="7.7.7" \
      org.opencontainers.image.vendor="KoreNet Sovereign Stack"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8080 \
    NO_STUBS=true \
    NO_MOCKS=true \
    PRODUCTION_MODE=true \
    STRICT_PRODUCTION=true

WORKDIR /app

RUN groupadd --system livinci \
    && useradd --system --gid livinci --home-dir /app --shell /usr/sbin/nologin livinci

FROM base AS builder
COPY services/livinci-orchestrator/requirements.txt /tmp/requirements.txt
RUN pip install --upgrade pip \
    && pip install -r /tmp/requirements.txt

FROM base AS runtime
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY services/livinci-orchestrator/main.py /app/main.py
COPY services/livinci-orchestrator/security.py /app/security.py
COPY services/shared/agent_self_heartbeat.py /app/agent_self_heartbeat.py

RUN chown -R livinci:livinci /app
USER livinci

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/live', timeout=3)"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2", "--proxy-headers", "--forwarded-allow-ips", "*"]
