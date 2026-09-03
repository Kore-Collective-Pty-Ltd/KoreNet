# KoreOne Chip — multi-application secure-element control plane (propose-only).
# Provision / personalize / attest KoreOne chip containers. HSM-first attestation
# signing (digest-in/sig-out, key never leaves the HSM). No clear PAN / raw PII /
# raw biometrics ever stored. Chip termination is gated (runbook-executor).
# Self-contained build context is this directory:
#   az acr build --registry korenetsacr --image koreone-chip:TAG \
#     --file Dockerfile services/koreone-chip
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY hashing.py hsm.py chip_domain.py chip_store.py apdu.py app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
