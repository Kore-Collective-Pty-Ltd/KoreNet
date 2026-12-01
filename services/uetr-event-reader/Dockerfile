FROM python:3.12-slim-bookworm
# Build context is the repository root (docker build -f <Dockerfile> .).
WORKDIR /app
COPY services/uetr-event-reader/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY korenet_infrastructure/middleware/event_bus_connector.py ./event_bus_connector.py
COPY services/uetr-event-reader/uetr_event_reader ./uetr_event_reader
RUN useradd -r -u 1000 reader
USER 1000
EXPOSE 8080
CMD ["uvicorn", "uetr_event_reader.app:app", "--host", "0.0.0.0", "--port", "8080"]
