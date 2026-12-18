# Build context is the services/ directory so the shared doctrine modules
# (services/shared) and this service (services/koreliquidity-intel) are both available:
#   az acr build --registry korenetsacr --image koreliquidity-intel:TAG \
#     --file services/koreliquidity-intel/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY koreliquidity-intel/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Cache-bust: ACR Tasks caches the COPY layer; bump CACHEBUST (--build-arg) to
# force the doctrine modules to re-copy when their contents change.
ARG CACHEBUST=0
# Canonical shared modules (single source of truth in services/shared).
COPY shared/koreid.py shared/liquidity_risk.py shared/liquidity_intelligence.py /app/
COPY koreliquidity-intel/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
