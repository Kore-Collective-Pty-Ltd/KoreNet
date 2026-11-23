# KoreNet multi-bank node — one deployment serves every registered bank.
#
# Build context is THIS directory, not services/ — the parent holds ~47k files
# and silently stalls the Windows ACR client while packing (exit 0, no run).
#   cd services/bank-node
#   az acr build --registry korenetsacr --image bank-node:TAG --file Dockerfile .
#
# bank_profiles is copied in because it is the bank registry: without it the
# node cannot tell which banks exist and refuses every callback.
FROM python:3.11-slim
WORKDIR /app

ENV PIP_PROGRESS_BAR=off PIP_NO_COLOR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ARG CACHEBUST=0
COPY bank_node.py callback_bridge.py app.py /app/
COPY vendor/korenet_infrastructure /app/korenet_infrastructure

RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
