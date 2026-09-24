FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY korebridge_federation_signer ./korebridge_federation_signer

# Non-root runtime.
RUN useradd --create-home --uid 10001 signer
USER signer

EXPOSE 8088

# Auth is on by default; FEDERATION_SIGNER_TOKEN must be provided.
ENV FEDERATION_SIGNER_MODE=keys \
    FEDERATION_SIGNER_PORT=8088

ENTRYPOINT ["python", "-m", "korebridge_federation_signer"]
