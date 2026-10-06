FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config.py classify.py eventbus.py remediate.py worker.py ./

USER 1000
CMD ["python", "worker.py"]
