# Build context is services/ so the shared fleet heartbeat emitter stays
# single-sourced. From services/:
#   az acr build --registry korenetsacr --image qsm-relay:TAG --file qsm-relay/Dockerfile .
FROM python:3.12-slim

WORKDIR /app
COPY qsm-relay/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY qsm-relay/qsm_relay/ /app/qsm_relay/
COPY shared/agent_self_heartbeat.py /app/agent_self_heartbeat.py
ENV PYTHONPATH=/app
USER 10001
EXPOSE 8080
CMD ["uvicorn", "qsm_relay.app:app", "--host", "0.0.0.0", "--port", "8080"]
