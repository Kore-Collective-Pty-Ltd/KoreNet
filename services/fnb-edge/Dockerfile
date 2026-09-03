# FNB sovereign edge — egress point for FNB traffic.
# Context is this directory, not services/ — the parent holds ~47k files and
# stalls the ACR client while packing.
#   az acr build --registry korenetsacr --image fnb-edge:TAG \
#     --file Dockerfile services/fnb-edge
FROM python:3.11-slim
WORKDIR /app
# Plain-ASCII pip output; unicode spinners crash the Windows az acr build client.
ENV PIP_PROGRESS_BAR=off PIP_NO_COLOR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY config.py fnb_transport.py fnb_client.py eventbus.py app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
