# Build context: repository root (needs services/shared for korenet_auth et al)
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r korenet && useradd -r -g korenet -u 1000 appuser
COPY services/ecostress-lab/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=appuser:korenet services/ecostress-lab/ .
COPY --chown=appuser:korenet services/shared/ /shared/
EXPOSE 8080
USER 1000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1
CMD ["python", "app.py"]
