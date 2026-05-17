FROM python:3.11-slim
LABEL version="7.7.7" \
      org.opencontainers.image.title="mt910-force-api" \
      org.opencontainers.image.vendor="KoreNet"

WORKDIR /app

# Install dependencies and create non-root user
RUN pip install --no-cache-dir fastapi uvicorn pydantic \
    && apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r korenet && useradd -r -g korenet -u 1000 appuser

COPY --chown=appuser:korenet main.py .

# Run as non-root
USER 1000

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
