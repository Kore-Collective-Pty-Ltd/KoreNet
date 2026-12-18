# Investec Programmable Banking integration (read-only observability).
#   az acr build --registry korenetsacr --image investec-pb:TAG \
#     --file services/investec-pb/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY investec-pb/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY investec-pb/config.py investec-pb/investec_client.py investec-pb/eventbus.py investec-pb/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
