FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy application files
COPY core/ /app/core/
COPY bin/ /app/bin/
COPY modules/ /app/modules/
COPY koreops /app/koreops
COPY README.md /app/README.md

# Install Python dependencies
RUN pip install --no-cache-dir \
    requests \
    aiohttp \
    fastapi \
    uvicorn[standard] \
    pydantic

# Create necessary directories
RUN mkdir -p /app/logs /app/metrics /app/state /app/deployments

# Make scripts executable
RUN chmod +x /app/koreops && \
    chmod +x /app/core/*.py

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV KOREOPS_VERSION=2.4.0

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python3 /app/core/validation_monitor.py || exit 1

# Expose port for API (if needed in future)
EXPOSE 8080

# Default command - Start API server
CMD ["python3", "-m", "uvicorn", "core.koreops_api:app", "--host", "0.0.0.0", "--port", "8080"]
