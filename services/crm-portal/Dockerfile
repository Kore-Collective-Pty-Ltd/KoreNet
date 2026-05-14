FROM python:3.11-slim AS builder

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ── Runtime image ────────────────────────────────────────────────────────────
FROM python:3.11-slim

LABEL org.opencontainers.image.title="KoreNet CRM Portal" \
      org.opencontainers.image.vendor="KoreNet" \
      org.opencontainers.image.licenses="Proprietary"

# Create non-root user (UID 1001)
RUN groupadd -r korenet && useradd -r -g korenet -u 1001 crm

# Install curl for health checks, then clean up
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin/gunicorn /usr/local/bin/gunicorn

WORKDIR /app
COPY --chown=crm:korenet . .

# Gunicorn needs a writable tmp dir; app writes nothing else at runtime
RUN mkdir -p /tmp/gunicorn && chown -R crm:korenet /tmp/gunicorn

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
     "--tmp-upload-dir", "/tmp/gunicorn", \
     "app:app"]
