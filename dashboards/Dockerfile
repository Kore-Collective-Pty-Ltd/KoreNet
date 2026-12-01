# KoreNet dashboards service — serves ui.jsx control-plane dashboard.
# Observability: /healthz /health /readyz /metrics via korenet_observability;
# App Insights/OTel via APPLICATIONINSIGHTS_CONNECTION_STRING (Key Vault).
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m -u 1000 appuser && chown -R appuser /app
USER appuser
EXPOSE 8080
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "120", "main:app"]
