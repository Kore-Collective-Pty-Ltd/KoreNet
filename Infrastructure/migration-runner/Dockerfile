FROM python:3.12-slim
LABEL version="7.7.7"

WORKDIR /app

RUN apt-get update && apt-get install -y \
    postgresql-client \
    bash \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    psycopg2-binary \
    prometheus-client \
    pika \
    redis \
    requests

COPY migration_runner.py /app/
RUN chmod +x /app/migration_runner.py

COPY korenet /app/korenet

EXPOSE 8080 9090

CMD ["python3", "/app/migration_runner.py"]
