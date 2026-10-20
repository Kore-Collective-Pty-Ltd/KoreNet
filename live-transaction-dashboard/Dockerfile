FROM python:3.11-slim

RUN pip install --no-cache-dir flask

WORKDIR /app
COPY live-transaction-dashboard/server.py .
COPY config /app/config

ENV DASHBOARD_HOST=0.0.0.0
ENV DASHBOARD_PORT=8787
EXPOSE 8787

CMD ["python", "server.py"]
