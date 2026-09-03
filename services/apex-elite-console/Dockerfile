FROM python:3.11-slim

WORKDIR /app

COPY apex-elite-console/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY apex-elite-console/app.py .
COPY apex-elite-console/korenet_auth.py .
COPY apex-elite-console/apex_elite_control_plane.py .
COPY shared /app/shared

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "120", "app:app"]
