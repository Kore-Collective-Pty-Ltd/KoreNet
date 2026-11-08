FROM python:3.11-slim
LABEL version="7.7.12"

WORKDIR /app

# Copy requirements first for better caching (all deps use binary wheels, no gcc needed)
COPY api/fastapi/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code and shared infrastructure package
COPY api/fastapi/ .
COPY korenet_infrastructure/ korenet_infrastructure/
COPY config/runbooks/rb-autonomous-operator-access-v1.yaml config/runbooks/rb-autonomous-operator-access-v1.yaml
COPY governance/bank-root/ governance/bank-root/
COPY config/governance/ config/governance/

# Expose port
EXPOSE 8080

# Run the application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
