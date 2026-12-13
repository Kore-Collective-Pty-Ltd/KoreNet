# Build context is services/:
#   az acr build --registry korenetsacr --image fleet-heartbeat-adapter:TAG \
#     --file services/fleet-heartbeat-adapter/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY fleet-heartbeat-adapter/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY shared/agent_self_heartbeat.py /app/agent_self_heartbeat.py
COPY fleet-heartbeat-adapter/app.py /app/app.py
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8091
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8091", "--workers", "1"]
