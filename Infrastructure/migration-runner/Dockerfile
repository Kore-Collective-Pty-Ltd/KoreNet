FROM python:3.12-slim
LABEL version="77.7.7"

WORKDIR /app

RUN apt-get update && apt-get install -y \
    postgresql-client \
    bash \
    wget \
    apt-transport-https \
    ca-certificates \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

RUN wget https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb -O /tmp/packages-microsoft-prod.deb \
    && dpkg -i /tmp/packages-microsoft-prod.deb \
    && rm /tmp/packages-microsoft-prod.deb \
    && apt-get update \
    && apt-get install -y dotnet-sdk-10.0 \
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
