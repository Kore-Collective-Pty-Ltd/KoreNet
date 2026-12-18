# Build context is the services/ directory so the shared doctrine modules
# (services/shared) and this service (services/korepipeline) are both available:
#   az acr build --registry korenetsacr --image korepipeline:TAG \
#     --file services/korepipeline/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korepipeline/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
# Canonical shared modules (single source of truth in services/shared).
COPY shared/koreid.py shared/kore_financial_pipeline.py shared/kore_pipeline_integration.py shared/kore_pipeline_reporting.py shared/kore_pipeline_risk.py /app/
COPY korepipeline/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
