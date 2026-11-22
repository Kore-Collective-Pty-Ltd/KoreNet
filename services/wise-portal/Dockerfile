FROM python:3.11-slim

WORKDIR /app

COPY wise-portal/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY wise-portal/app.py .
COPY wise-portal/korenet_auth.py .
COPY wise-portal/apex_elite_control_plane.py .
COPY wise-portal/omega777_site.py .
COPY wise-portal/currency_controls.py .
COPY wise-portal/uk_modulus.py .
COPY wise-portal/uk_modulus_ruleset.json .
COPY shared /app/shared

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "120", "app:app"]
