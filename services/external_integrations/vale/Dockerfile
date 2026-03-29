FROM python:3.11-slim
LABEL version="77.7.7"

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    pkg-config \
    libssl-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY vale-requirements.txt .
RUN pip install --no-cache-dir -r vale-requirements.txt

# Copy application code
COPY services/external_integrations/vale_generic_bridge.py services/external_integrations/
COPY services/external_integrations/vale_webhook_endpoint.py services/external_integrations/

# Create necessary directories
RUN mkdir -p /app/fabric /app/logs

# Set environment variables
ENV PYTHONPATH=/app
ENV FABRIC_NETWORK_PATH=/app/fabric/network
ENV FABRIC_CHANNEL_NAME=korenet-channel
ENV FABRIC_CHAINCODE_NAME=external-integration-chaincode
ENV LOG_LEVEL=INFO

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:5000/health || exit 1

# Expose port
EXPOSE 5000

# Run the application
CMD ["python", "-m", "services.external_integrations.vale_webhook_endpoint"]