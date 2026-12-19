FROM python:3.11-slim
LABEL version="77.7.40" \
      org.opencontainers.image.title="treasury-assert" \
      org.opencontainers.image.vendor="KoreNet" \
      korenet.protocol="OMEGA-ULTRA-OMEGA777-GODMODE-ETERNAL-SATOSHI" \
      korenet.tier="Sovereign Apex Military Enterprise"

WORKDIR /app

RUN pip install --no-cache-dir fastapi==0.109.0 uvicorn==0.27.0 pydantic==2.5.3 "PyJWT[crypto]==2.8.0" pyyaml==6.0.1 \
    && apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r korenet && useradd -r -g korenet -u 1000 appuser \
    && mkdir -p /data && chown appuser:korenet /data

COPY --chown=appuser:korenet main.py security.py payroll_funding_validation.py ./

USER 1000
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
