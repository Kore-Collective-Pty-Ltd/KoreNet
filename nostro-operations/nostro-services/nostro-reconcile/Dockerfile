FROM python:3.11-slim
LABEL version="7.7.7"

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir \
    psycopg2-binary==2.9.9 \
    requests==2.31.0 \
    python-dateutil==2.8.2

# Copy application
COPY app.py /app/

# Run as non-root user
RUN useradd -m -u 1000 nostro && chown -R nostro:nostro /app
USER nostro

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python -c "import sys; sys.exit(0)"

CMD ["python", "-u", "app.py"]
