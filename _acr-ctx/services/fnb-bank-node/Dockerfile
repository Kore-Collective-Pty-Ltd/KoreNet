# KoreNet FNB bank-facing node.
#
# Build context is THIS directory, not services/ — the parent holds ~47k files
# and silently stalls the Windows ACR client while packing (exit 0, no run).
#   cd services/fnb-bank-node
#   az acr build --registry korenetsacr --image fnb-bank-node:TAG --file Dockerfile .
FROM python:3.11-slim
WORKDIR /app

ENV PIP_PROGRESS_BAR=off PIP_NO_COLOR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ARG CACHEBUST=0
COPY peer.py app.py /app/

RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
