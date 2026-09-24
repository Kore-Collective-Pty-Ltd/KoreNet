# KoreNet Omega 10 — AI Compliance Mesh
#
# Build context is this service directory:
#   az acr build --registry korenetsacr \
#     --image omega10-compliance-mesh:TAG \
#     --file services/omega10/compliance-mesh/Dockerfile \
#     services/omega10/compliance-mesh
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ARG CACHEBUST=0
COPY acm/ /app/acm/
COPY app.py /app/app.py

RUN useradd -m -u 1000 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080
ENV HEALTH_PORT=8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
