FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir kafka-python psycopg2-binary requests
CMD ["python", "app.py"]
