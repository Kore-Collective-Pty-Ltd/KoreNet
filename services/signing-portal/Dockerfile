FROM python:3.11-slim
<<<<<<< origin/main
LABEL version="7.7.10" \
=======
LABEL version="7.7.9" \
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
      org.opencontainers.image.title="signing-portal" \
      org.opencontainers.image.vendor="KoreNet"

ENV PYTHONIOENCODING=utf-8

WORKDIR /app

# Copy requirements first (includes auth deps: PyJWT, cryptography, msal)
COPY services/signing-portal/requirements.txt /app/

# Install dependencies, curl for healthcheck, and create non-root user
RUN pip install --no-cache-dir -r requirements.txt \
    && apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r korenet && useradd -r -g korenet -u 1000 appuser

# Copy application + shared modules (app.py imports shared helpers from ../shared)
COPY services/signing-portal/ /app/
COPY services/shared/ /shared/
RUN chown -R appuser:korenet /app /shared

# Run as non-root
USER 1000

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

# Run with gunicorn
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "4", "--timeout", "120", "app:app"]
