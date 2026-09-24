FROM python:3.11-slim
LABEL version="7.7.9-hotfix2" \
      org.opencontainers.image.title="external-integrations" \
      org.opencontainers.image.vendor="KoreNet"

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    pkg-config \
    libssl-dev \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r korenet && useradd -r -g korenet -u 1000 appuser

COPY services/external_integrations/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt grpcio-tools==1.65.5

COPY services/database/proto/ /tmp/proto/
RUN cd /tmp/proto && \
    python -m grpc_tools.protoc -I. --python_out=/app --grpc_python_out=/app database_service.proto && \
    rm -rf /tmp/proto

COPY --chown=appuser:korenet services/external_integrations/ /app/services/external_integrations/
COPY --chown=appuser:korenet services/database/ /app/services/database/

RUN mkdir -p /app/fabric /app/credentials /app/logs \
    && chown -R appuser:korenet /app/fabric /app/credentials /app/logs

ENV PYTHONPATH=/app
ENV FABRIC_NETWORK_PATH=/app/fabric/network
ENV FABRIC_CHANNEL_NAME=korenet-channel
ENV FABRIC_CHAINCODE_NAME=external-integration-chaincode
ENV LOG_LEVEL=INFO

USER 1000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["python", "-m", "services.external_integrations.vale_webhook_endpoint"]
