FROM python:3.11-slim
WORKDIR /app
COPY services/tier-one-trading/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/tier-one-trading/ .
COPY services/shared/korenet_auth.py ./korenet_auth.py
COPY config/fleet/kcm-upstream-sources.v1.json ./config/kcm-upstream-sources.v1.json
RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app
USER 10001
EXPOSE 8080
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "60", "app:app"]
