# KoreNet AutoHeal Remediation Controller
# Version: 0.1.0
#
# Least-invasive controller image. Runs as a non-root user, is read-only
# root-filesystem friendly, and exposes /healthz for a container HEALTHCHECK.

FROM python:3.11-slim

# Do not write .pyc files, unbuffered stdout for structured JSON logs.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HEALTH_PORT=8088 \
    METRICS_PORT=9090

WORKDIR /app

# Install dependencies first for better layer caching.
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Application code.
COPY controller.py /app/controller.py

# Create and switch to a non-root user (read-only-rootfs friendly: we never
# write to the filesystem at runtime).
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin autoheal
USER 10001

EXPOSE 8088 9090

# HEALTHCHECK hits the in-process /healthz endpoint.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os,urllib.request,sys; \
sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.getenv('HEALTH_PORT','8088'), timeout=4).status==200 else sys.exit(1)"

CMD ["python", "controller.py"]
