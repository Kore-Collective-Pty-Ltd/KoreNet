FROM python:3.11-slim-bookworm AS builder

# Build context MUST be the repo root (see .github/workflows/deploy-crm-portal.yml:
#   az acr build --file services/crm-portal/Dockerfile .
# so paths below are repo-root-relative. Install the PORTAL requirements (which
# pin gunicorn) — NOT the repo-root requirements.txt, which omits gunicorn.
WORKDIR /build
COPY services/crm-portal/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim-bookworm

LABEL org.opencontainers.image.title="KoreNet CRM Portal" \
      org.opencontainers.image.vendor="KoreNet" \
      org.opencontainers.image.licenses="Proprietary"

RUN groupadd -r korenet && useradd -r -g korenet -u 1001 crm

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates unixodbc \
    && curl -fsSLo /tmp/packages-microsoft-prod.deb https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb \
    && dpkg -i /tmp/packages-microsoft-prod.deb \
    && apt-get update && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && rm /tmp/packages-microsoft-prod.deb \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages

# App code lands directly in /app so `gunicorn app:app` (WORKDIR /app) resolves.
WORKDIR /app
COPY services/crm-portal/ .
COPY services/shared/ /shared/
# Bundle the FULL korenet_infrastructure package so lazy imports like
# `from korenet_infrastructure.sovereign.payroll_letter_fx import ...` resolve.
COPY korenet_infrastructure/ /app/korenet_infrastructure/
ENV PYTHONPATH=/app
RUN mkdir -p /tmp/gunicorn && chown -R crm:korenet /tmp/gunicorn /app /shared

USER 1001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -fsS http://localhost:8080/health || exit 1

CMD ["python", "-m", "gunicorn", \
     "--bind", "0.0.0.0:8080", \
     "--timeout", "600", \
     "--workers", "4", \
     "--worker-connections", "200", \
     "--keep-alive", "5", \
     "app:app"]