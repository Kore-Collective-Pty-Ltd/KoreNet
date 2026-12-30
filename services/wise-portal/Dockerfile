FROM python:3.11-slim

WORKDIR /app

# Build context is the repository root (build-and-push.yml runs
# `docker build -f services/wise-portal/Dockerfile .` from the root).
COPY services/wise-portal/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/wise-portal/app.py .
COPY services/wise-portal/korenet_auth.py .
COPY services/wise-portal/apex_elite_control_plane.py .
COPY services/wise-portal/omega777_site.py .
COPY services/wise-portal/currency_controls.py .
COPY services/wise-portal/uk_modulus.py .
COPY services/wise-portal/uk_modulus_ruleset.json .
COPY services/wise-portal/wise_payments.py .
COPY config/supernodes/omega-capability-certification.v1.json /app/config/supernodes/omega-capability-certification.v1.json
COPY services/shared /app/shared

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "120", "app:app"]
