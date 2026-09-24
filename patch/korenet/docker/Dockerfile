FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_PROGRESS_BAR=off

WORKDIR /app

# Build context is the korenet/ directory.
# Install dependencies first for better layer caching.
COPY ops/requirements.txt /app/ops/requirements.txt
RUN pip install --no-cache-dir --quiet -r ops/requirements.txt

# Application source.
COPY ops/ /app/ops/

# Run as a non-root user (KoreNet doctrine).
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin appuser \
    && chown -R 10001:10001 /app
USER 10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=4).status==200 else 1)"

CMD ["python", "-u", "ops/controller.py"]