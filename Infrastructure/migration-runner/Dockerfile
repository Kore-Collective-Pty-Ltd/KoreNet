FROM python:3.12-slim-bookworm
LABEL version="7.7.7"

WORKDIR /app

RUN apt-get update && apt-get install -y \
    postgresql-client \
    bash \
    wget \
    apt-transport-https \
    ca-certificates \
    gnupg \
    libicu-dev \
    libicu72 \
    locales \
    && sed -i 's/# en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen \
    && locale-gen \
    && rm -rf /var/lib/apt/lists/*

ENV LANG=en_US.UTF-8
ENV LC_ALL=en_US.UTF-8
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1

RUN wget https://dot.net/v1/dotnet-install.sh -O /tmp/dotnet-install.sh \
    && chmod +x /tmp/dotnet-install.sh \
    && /tmp/dotnet-install.sh --channel 10.0 --install-dir /usr/share/dotnet \
    && ln -s /usr/share/dotnet/dotnet /usr/local/bin/dotnet \
    && rm /tmp/dotnet-install.sh

# Preinstall dotnet-ef matching the fleet's EF Core version. The runner's
# runtime 'dotnet tool install' resolves a package missing
# DotnetToolSettings.xml and fails, crashlooping the pod.
RUN dotnet tool install --global dotnet-ef --version 10.0.3 \
    && ln -s /root/.dotnet/tools/dotnet-ef /usr/local/bin/dotnet-ef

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
