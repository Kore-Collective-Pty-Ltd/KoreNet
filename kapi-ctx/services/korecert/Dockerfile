# korecert — KoreNet Certification & Verification service.
#
# Build context is the services/ directory so the shared modules
# (services/shared) and this service (services/korecert) are both available:
#   az acr build --registry korenetsacr --image korecert:TAG \
#     --file services/korecert/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korecert/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Cache-bust: ACR Tasks caches the COPY layer; bump CACHEBUST (--build-arg) to
# force the shared module to re-copy when its contents change.
ARG CACHEBUST=0
# Canonical shared module (single source of truth in services/shared).
COPY shared/certification_engine.py /app/
COPY korecert/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
