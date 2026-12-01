FROM python:3.11-slim
WORKDIR /app
COPY nostro-services/common/korenet_observability.py /app/
COPY nostro-services/fx-monitor/ /app/
RUN pip install --no-cache-dir azure-servicebus psycopg2-binary requests
CMD ["python", "app.py"]
