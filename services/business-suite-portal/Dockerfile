FROM python:3.11-slim

WORKDIR /app

COPY business-suite-portal/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY business-suite-portal/ .
COPY shared/ /shared/

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

ENV KORENET_API_BASE=http://korenet-api:8000 \
    AUTH_BYPASS_PATHS=/health,/health/live,/health/ready,/api/apex/integration-status

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--threads", "8", "--timeout", "120", "app:app"]
