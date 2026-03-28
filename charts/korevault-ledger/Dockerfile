FROM python:3.11-slim
LABEL version="77.7.7"

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create data directory
RUN mkdir -p /data

EXPOSE 80 50051

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:80/health')" || exit 1

ENTRYPOINT ["python", "ledger_service.py"]
