FROM python:3.12-slim
LABEL version="77.7.7"

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY orchestrator.py .
COPY api_server.py .

# Expose ports
EXPOSE 8000 50070

# Run the orchestration API server
CMD ["python", "api_server.py"]
