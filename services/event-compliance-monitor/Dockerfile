# KoreNet Event Compliance Monitor (enhancement #88) — read-only / shadow-mode.
FROM python:3.11-slim
WORKDIR /app
COPY event-compliance-monitor/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY event-compliance-monitor/eventcompliance/ /app/eventcompliance/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "eventcompliance.app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
