FROM python:3.11-slim
LABEL version="7.7.7" \
      org.opencontainers.image.title="escrow-webhook" \
      org.opencontainers.image.vendor="KoreNet"

WORKDIR /app

# Install dependencies and create non-root user
COPY services/escrow-webhook/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r korenet && useradd -r -g korenet -u 1000 appuser

# Copy application
COPY --chown=appuser:korenet services/escrow-webhook/app.py .
COPY --chown=appuser:korenet services/escrow-webhook/apex_elite_control_plane.py .
# Canonical payment-truth contract (single source of truth in services/shared).
COPY --chown=appuser:korenet services/shared/koreid.py services/shared/payment_truth.py .

# Run as non-root
USER 1000

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

# Run with gunicorn
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "60", "app:app"]