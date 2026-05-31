FROM python:3.12-slim
LABEL version="7.7.7"

WORKDIR /app

RUN apt-get update && apt-get install -y \
    postgresql-client \
    bash \
    wget \
    apt-transport-https \
    ca-certificates \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

RUN wget https://dot.net/v1/dotnet-install.sh -O /tmp/dotnet-install.sh \
    && chmod +x /tmp/dotnet-install.sh \
    && /tmp/dotnet-install.sh --channel 9.0 --install-dir /usr/share/dotnet \
    && ln -s /usr/share/dotnet/dotnet /usr/local/bin/dotnet \
    && rm /tmp/dotnet-install.sh

RUN pip install --no-cache-dir \
    psycopg2-binary \
    prometheus-client \
    pika \
    redis \
    requests

COPY migration_runner.py /app/
RUN chmod +x /app/migration_runner.py

EXPOSE 8080 9090

CMD ["python3", "/app/migration_runner.py"]
