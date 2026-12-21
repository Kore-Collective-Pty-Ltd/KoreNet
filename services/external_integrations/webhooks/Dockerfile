FROM python:3.11-slim
LABEL version="7.7.7"

WORKDIR /app
ENV PYTHONIOENCODING=utf-8

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    pkg-config \
    libssl-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY services/external_integrations/webhooks/webhook-requirements.txt .
RUN pip install --no-cache-dir -r webhook-requirements.txt

# Copy application code
COPY services/external_integrations/webhooks/ ./webhooks/

# Create necessary directories
RUN mkdir -p /app/fabric /app/logs /app/webhook-secrets

# Set environment variables
ENV PYTHONPATH=/app
ENV FABRIC_NETWORK_PATH=/app/fabric/network
ENV FABRIC_CHANNEL_NAME=korenet-channel
ENV FABRIC_CHAINCODE_NAME=external-integration-chaincode
ENV LOG_LEVEL=INFO

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:3000/health || exit 1

# Expose port
EXPOSE 3000

# Run the application
CMD ["python", "-m", "webhooks.webhook_handler"]