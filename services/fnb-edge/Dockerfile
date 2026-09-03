# FNB sovereign edge — egress point for FNB traffic.
#   az acr build --registry korenetsacr --image fnb-edge:TAG \
#     --file services/fnb-edge/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY fnb-edge/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY fnb-edge/config.py fnb-edge/fnb_transport.py fnb-edge/fnb_client.py fnb-edge/eventbus.py fnb-edge/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
