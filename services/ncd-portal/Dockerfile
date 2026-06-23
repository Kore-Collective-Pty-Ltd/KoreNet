FROM python:3.11-slim

LABEL org.opencontainers.image.title="KoreNet NCD Portal" \
      org.opencontainers.image.vendor="KoreNet" \
      org.opencontainers.image.licenses="Proprietary"

# LibreOffice must be installed as root; retry loop for transient apt failures
RUN echo 'Acquire::Retries "10";' > /etc/apt/apt.conf.d/80retries \
    && echo 'Acquire::http::Timeout "120";' >> /etc/apt/apt.conf.d/80retries \
    && echo 'Acquire::https::Timeout "120";' >> /etc/apt/apt.conf.d/80retries \
    && for i in 1 2 3 4 5; do \
        apt-get update && apt-get install -y --no-install-recommends \
            libreoffice-writer curl \
        && rm -rf /var/lib/apt/lists/* && break; \
        echo "apt retry $i failed, sleeping 30s..."; sleep 30; rm -rf /var/lib/apt/lists/*; \
    done

# Create non-root user (UID 1002)
RUN groupadd -r korenet && useradd -r -g korenet -u 1002 ncd

WORKDIR /app
COPY services/ncd-portal/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY services/ncd-portal/ .
COPY services/shared/ /shared/
# Minimal korenet_infrastructure package required at runtime. Without this the
# portal raises ModuleNotFoundError when issuing an NCD:
#   - uetr.py: from korenet_infrastructure.uetr import new_uetr / canonical_uetr
#   - persistence leaf modules: from korenet_infrastructure.persistence.identifier_schema
#     import upsert_instrument_identifiers (searchable UETR/ISIN/CUSIP/CINS sync).
# The persistence/ dir is shipped WITHOUT its __init__.py on purpose so it loads
# as a PEP 420 namespace package — that avoids executing the heavy real
# persistence/__init__.py (which pulls in the full pg_database subsystem).
COPY korenet_infrastructure/__init__.py korenet_infrastructure/uetr.py /app/korenet_infrastructure/
COPY korenet_infrastructure/persistence/identifier_schema.py \
     korenet_infrastructure/persistence/sync_ledger_schema.py \
     korenet_infrastructure/persistence/ncd_dashboard_store.py \
     /app/korenet_infrastructure/persistence/
RUN mkdir -p /app/assets
COPY assets/korenation_crest.png assets/korenation_seal.png /app/assets/
COPY config/banks/ /app/repo/config/banks/
COPY registries/ /app/repo/registries/
COPY Tools/ /app/repo/tools/
ENV NCD_REPO_ROOT=/app/repo

# LibreOffice needs a writable home and tmp dir
RUN mkdir -p /data /tmp/libreoffice && chown -R ncd:korenet /data /tmp/libreoffice /app

USER 1002

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
    CMD curl -fsS http://localhost:8080/health || exit 1

# Threaded worker keeps /health (liveness) responsive while a request is busy
# with long synchronous NCD pack generation (LibreOffice PDF conversion can take
# ~60s). A single blocking sync worker starved the liveness probe and caused the
# pod to be killed/restarted mid-issuance. One process bounds LibreOffice memory;
# threads provide concurrency for health checks + I/O-bound work.
CMD ["python", "-m", "gunicorn", "--bind", "0.0.0.0:8080", "--worker-class", "gthread", "--workers", "1", "--threads", "8", "--timeout", "300", "--graceful-timeout", "30", "app:app"]
