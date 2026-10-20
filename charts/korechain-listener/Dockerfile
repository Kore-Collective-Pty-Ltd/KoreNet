# KoreChain Listener — real LockMint relayer host (no stub).
# BUILD CONTEXT MUST BE THE REPOSITORY ROOT so the production relayer module is
# copied in as the single source of truth (no vendored duplicate):
#   docker build -f charts/korechain-listener/Dockerfile -t korechain-listener .
#   az acr build --registry korenetsacr \
#       --image korechain-listener:<tag> \
#       --file charts/korechain-listener/Dockerfile .
FROM python:3.11-slim
LABEL version="7.7.7"

WORKDIR /app

# Install dependencies
COPY charts/korechain-listener/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Real relayer (single source of truth) + service host. No stub.
COPY korenet_infrastructure/bridges/lockmint_relayer.py ./lockmint_relayer.py
COPY charts/korechain-listener/listener_service.py .
COPY charts/korechain-listener/security.py .

EXPOSE 80 50051

# Liveness probe — process up. Relayer readiness is exposed via /ready and /health.
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD python -c "import requests,sys; sys.exit(0 if requests.get('http://localhost:80/healthz').ok else 1)" || exit 1

ENTRYPOINT ["python", "listener_service.py"]
