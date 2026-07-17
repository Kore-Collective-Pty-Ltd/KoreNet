FROM python:3.11-slim
LABEL maintainer="KoreNet Engineering <engineering@korenet.cloud>"
LABEL description="KoreNet African AI Engine — Pan-African Sovereign Intelligence Sidecar"
LABEL version="2.0.0"

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY apex_elite_control_plane.py .

RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8090

ENV PYTHONUNBUFFERED=1 \
    AFRICAN_AI_TIER=sovereign_apex \
    UBUNTU_MODE=enabled \
    PORT=8090

CMD ["gunicorn", "--bind", "0.0.0.0:8090", "--workers", "2", "--timeout", "60", "--access-logfile", "-", "app:app"]