FROM python:3.11-slim-bookworm
LABEL version="7.7.8-repair" \
      org.opencontainers.image.title="external-integrations" \
      org.opencontainers.image.vendor="KoreNet"

WORKDIR /app

# Install system dependencies, Microsoft ODBC Driver 18 for SQL Server
# (required by services/database/sqlserver_store.py -> pyodbc) and create
# non-root user
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb \
    && rm -f /tmp/packages-microsoft-prod.deb \
    && apt-get update && ACCEPT_EULA=Y apt-get install -y \
    gcc \
    pkg-config \
    libssl-dev \
    curl \
    msodbcsql18 \
    unixodbc \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r korenet && useradd -r -g korenet -u 1000 appuser

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY --chown=appuser:korenet services/external_integrations/ services/external_integrations/
COPY --chown=appuser:korenet services/database/ services/database/
COPY --chown=appuser:korenet services/shared/ services/shared/
COPY --chown=appuser:korenet database_service_pb2.py database_service_pb2_grpc.py ./
COPY --chown=appuser:korenet chaincode/ chaincode/

# Service-specific deps (pika, motor, prometheus-client, grpcio-reflection)
# required by services.database.fabric_first_database_service.
RUN pip install --no-cache-dir -r services/external_integrations/requirements.txt \
    && pip install --no-cache-dir -r services/database/requirements-sqlserver.txt

# Create necessary directories with correct ownership
RUN mkdir -p /app/fabric /app/credentials /app/logs \
    && chown -R appuser:korenet /app/fabric /app/credentials /app/logs

# Set environment variables
ENV PYTHONPATH=/app:/app/services/database:/app/services/shared
ENV FABRIC_NETWORK_PATH=/app/fabric/network
ENV FABRIC_CHANNEL_NAME=korenet-channel
ENV FABRIC_CHAINCODE_NAME=external-integration-chaincode
ENV LOG_LEVEL=INFO

# Run as non-root
USER 1000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["python", "-m", "services.external_integrations.vale_webhook_endpoint"]
