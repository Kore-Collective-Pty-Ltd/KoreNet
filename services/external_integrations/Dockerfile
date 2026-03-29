FROM python:3.11-slim
LABEL version="77.7.7"

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    pkg-config \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY services/external_integrations/ services/external_integrations/
COPY chaincode/ chaincode/

# Create necessary directories
RUN mkdir -p /app/fabric /app/credentials /app/logs

# Set environment variables
ENV PYTHONPATH=/app
ENV FABRIC_NETWORK_PATH=/app/fabric/network
ENV FABRIC_CHANNEL_NAME=korenet-channel
ENV FABRIC_CHAINCODE_NAME=external-integration-chaincode
ENV LOG_LEVEL=INFO

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Expose port
EXPOSE 8000

# Run the application
CMD ["python", "-m", "services.external_integrations.fabric_first_external_integration_service"]