FROM python:3.11-slim

WORKDIR /app

# Build context is the repository root (build-and-push.yml runs
# `docker build -f services/apex-elite-console/Dockerfile .` from the root).
COPY services/apex-elite-console/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/apex-elite-console/app.py .
COPY services/apex-elite-console/korenet_auth.py .
COPY services/apex-elite-console/apex_elite_control_plane.py .
COPY services/shared /app/shared

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "120", "app:app"]
