FROM python:3.11-slim
WORKDIR /app
COPY nostro-services/common/korenet_observability.py /app/
COPY nostro-services/stuck-retry/ /app/
RUN pip install --no-cache-dir requests azure-servicebus
CMD ["python", "app.py"]
