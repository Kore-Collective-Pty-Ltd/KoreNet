FROM python:3.11-slim
LABEL version="7.7.7"

WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY app.py orchestrator.py /app/

# Expose port
EXPOSE 8080

# Run with gunicorn
CMD ["python", "-m", "gunicorn", "--bind", "0.0.0.0:8080", "--workers", "4", "--timeout", "120", "app:app"]
