# KoreNet Workflow Orchestrator Service
# Production Dockerfile for comprehensive release workflow system
# Version: 7.7.7

FROM python:3.11-slim

LABEL maintainer="KoreNet Development Team"
LABEL version="77.7.7"
LABEL description="KoreNet Workflow Orchestrator Service"

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8080
ENV HOST=0.0.0.0

# Create app directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY orchestrator.py .
COPY api.py .
COPY __init__.py .

# Copy any additional configuration files
COPY config/ ./config/ 2>/dev/null || true

# Create non-root user
RUN useradd --create-home --shell /bin/bash korenet
RUN chown -R korenet:korenet /app
USER korenet

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

# Expose port
EXPOSE ${PORT}

# Start command
CMD ["python", "-m", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "4"]