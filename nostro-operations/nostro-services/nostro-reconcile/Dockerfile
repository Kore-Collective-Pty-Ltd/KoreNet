FROM python:3.11-slim
WORKDIR /app
COPY nostro-services/common/korenet_observability.py /app/
COPY nostro-services/nostro-reconcile/ /app/
RUN pip install --no-cache-dir psycopg2-binary requests azure-servicebus
CMD ["python", "app.py"]
