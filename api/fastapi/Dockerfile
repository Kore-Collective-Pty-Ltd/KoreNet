FROM python:3.11-slim
LABEL version="7.7.9"

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY api/fastapi/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy korenet_infrastructure package (needed by trade_finance_endpoints)
COPY korenet_infrastructure/ korenet_infrastructure/

# Copy application code
COPY api/fastapi/ .

# Expose port
EXPOSE 8080

# Run the application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
