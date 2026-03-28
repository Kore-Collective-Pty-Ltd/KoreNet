FROM python:3.11-slim
LABEL version="77.7.7"

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir flask gunicorn requests

# Copy application
COPY app.py orchestrator.py /app/

# Expose port
EXPOSE 8080

# Run with gunicorn
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "4", "--timeout", "120", "app:app"]
