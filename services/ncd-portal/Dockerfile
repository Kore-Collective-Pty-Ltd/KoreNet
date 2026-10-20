FROM python:3.11-slim-bookworm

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

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates unixodbc \
    && curl -fsSLo /tmp/packages-microsoft-prod.deb https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb \
    && dpkg -i /tmp/packages-microsoft-prod.deb \
    && apt-get update && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && rm /tmp/packages-microsoft-prod.deb \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (UID 1002)
RUN groupadd -r korenet && useradd -r -g korenet -u 1002 ncd

# Build context MUST be the repo root (see .github/workflows/deploy-ncd-portal.yml:
#   az acr build --file services/ncd-portal/Dockerfile .
# so paths below are repo-root-relative. Install the PORTAL requirements (which
# pin gunicorn) — NOT the repo-root requirements.txt, which omits gunicorn.
WORKDIR /app
COPY services/ncd-portal/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# App code lands directly in /app so `gunicorn app:app` (WORKDIR /app) resolves.
COPY services/ncd-portal/ .
COPY services/shared/ /shared/
# Bundle the FULL korenet_infrastructure package (uetr + persistence.*) so imports
# like `from korenet_infrastructure.persistence.ncd_dashboard_store import ...`
# resolve. Copying individual modules previously caused missing-module crashes
# when new submodules were added but not re-listed here.
COPY korenet_infrastructure/ /app/korenet_infrastructure/
ENV PYTHONPATH=/app
RUN mkdir -p /app/assets
COPY assets/korenation_crest.png assets/korenation_seal.png /app/assets/
COPY assets/branding/korenation_crest.png assets/branding/korenation_seal.png assets/branding/korelation_logo.png /app/assets/branding/
# Reference data is BAKED INTO the image (NCD_REPO_ROOT=/app/repo). There is no
# runtime volume mount at /app/repo, so these COPYs are required, not optional.
# .dockerignore restricts Tools/ to Tools/runbook-executor, so the tools copy is small.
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

CMD ["python", "-m", "gunicorn", "--bind", "0.0.0.0:8080", "--timeout", "300", "--workers", "1", "--threads", "8", "--worker-class", "gthread", "app:app"]
