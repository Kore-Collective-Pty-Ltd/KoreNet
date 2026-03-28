FROM python:3.11-slim
LABEL version="77.7.7"

WORKDIR /app

RUN pip install --no-cache-dir \
    flask==3.0.0 \
    requests==2.31.0 \
    prometheus_client==0.19.0 \
    psutil==5.9.6

COPY monitoring-dashboard.py /app/
COPY prometheus-exporter.py /app/
COPY integration-orchestrator.py /app/

RUN chmod +x /app/*.py

EXPOSE 5000 9090

ENV FLASK_ENV=production
ENV LOG_DIR=/var/log/korenet
ENV PYTHONUNBUFFERED=1

RUN mkdir -p /var/log/korenet && chmod 777 /var/log/korenet

CMD ["python3", "/app/monitoring-dashboard.py"]
