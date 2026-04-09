FROM python:3.13-slim
LABEL version="77.7.7"

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create output directories
RUN mkdir -p /tmp/stripe_diagnostics /tmp/compliance_reports

# Expose ports
EXPOSE 8080 50051

# Health check endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"

# Run enterprise orchestrator by default
CMD ["python", "enterprise_orchestrator.py", "--level", "world_expert"]
