FROM python:3.11-slim

WORKDIR /app

COPY wise-portal/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY wise-portal/app.py .
COPY wise-portal/korenet_auth.py .
COPY wise-portal/apex_elite_control_plane.py .
COPY shared /app/shared

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "120", "app:app"]
