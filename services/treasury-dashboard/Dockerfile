FROM python:3.11-slim

WORKDIR /app/services/treasury-dashboard

COPY services/treasury-dashboard/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/treasury-dashboard/ ./
COPY services/shared/fabricated_write_guard.py /app/services/shared/

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "4", "--timeout", "120", "app:app"]
