FROM python:3.11-slim AS builder

WORKDIR /build
COPY services/crm-portal/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim

LABEL org.opencontainers.image.title="KoreNet CRM Portal" \
      org.opencontainers.image.vendor="KoreNet" \
      org.opencontainers.image.licenses="Proprietary"

RUN groupadd -r korenet && useradd -r -g korenet -u 1001 crm

<<<<<<< HEAD
RUN apt-get update && apt-get install -y --no-install-recommends curl \
=======
# LibreOffice (core + writer) is required so the new-hire payslip backfill can
# convert the Kore Collective DOCX template to PDF on-pod. fonts-liberation
# keeps the rendered output substituting cleanly when the template references
# Microsoft fonts.
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        libreoffice-core \
        libreoffice-writer \
        fonts-liberation \
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin/gunicorn /usr/local/bin/gunicorn

WORKDIR /app
COPY services/crm-portal/ .
COPY services/shared/ /shared/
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