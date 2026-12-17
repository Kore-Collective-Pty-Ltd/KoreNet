FROM python:3.11-slim

WORKDIR /app

# Shared modules + symbolic KoreVault integration live in the repo tree.
COPY services/treasury-token-control-plane /app/service
COPY services/shared /app/shared
COPY symbolic /app/symbolic

WORKDIR /app/service
RUN pip install --no-cache-dir -r requirements.txt

ENV PORT=8080 \
    CONTROL_PLANE_DB=/data/control-plane.db \
    PYTHONUNBUFFERED=1

EXPOSE 8080
CMD ["gunicorn", "-w", "2", "-k", "gthread", "-b", "0.0.0.0:8080", "app:app"]
