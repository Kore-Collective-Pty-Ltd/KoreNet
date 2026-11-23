FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m -u 1000 appuser && mkdir -p /app/static && chown -R appuser:appuser /app/static
USER appuser
ENV ADMIN_STATIC_ROOT=/app/static \
    AUTH_BYPASS_PATHS=/login,/assets,/config.json,/vite.svg,/health,/healthz,/ready,/api/apex/integration-status
EXPOSE 8080
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "4", "--timeout", "120", "app:app"]
