FROM python:3.12-slim-bookworm
LABEL version="7.7.7"

WORKDIR /app

RUN apt-get update && apt-get install -y \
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

# .NET 10 SDK: every EF project in EF_PROJECTS targets net10.0 (global.json pins
# SDK 10.0.100). Channel 9.0 cannot build them.
RUN wget https://dot.net/v1/dotnet-install.sh -O /tmp/dotnet-install.sh \
    && chmod +x /tmp/dotnet-install.sh \
    && /tmp/dotnet-install.sh --channel 10.0 --install-dir /usr/share/dotnet \
    && ln -s /usr/share/dotnet/dotnet /usr/local/bin/dotnet \
    && rm /tmp/dotnet-install.sh

# Pre-install the EF Core tool at build time so 'dotnet ef database update' does
# not depend on a runtime tool install. Pin the tool to the EF Core 10 line used
# by the fleet; leaving it unpinned picks up dotnet-ef 11, which is incompatible
# with the net10.0 projects this image migrates.
# pymssql connects to the SQL Server estate for script execution and
# __EFMigrationsHistory drift reconciliation (SQL 2714 repair).
# The runtime tool install also resolves a package missing
# DotnetToolSettings.xml and fails, crashlooping the pod —
# preinstall with an explicit symlink into PATH.
ENV PATH="/root/.dotnet/tools:${PATH}"
RUN dotnet tool install --global dotnet-ef --version 10.0.3 \
    && ln -s /root/.dotnet/tools/dotnet-ef /usr/local/bin/dotnet-ef

RUN pip install --no-cache-dir \
    pymssql \
    prometheus-client \
    pika \
    redis \
    requests \
    azure-storage-blob

# Bake the repository source tree. Build context MUST be the complete repo
# root, not a hand-filtered project closure. Runtime 'dotnet ef' builds span
# transitive project references and Content/None copy items; an incomplete
# closure surfaces only as generic 'Build failed' errors inside the job.
# Preferred local-context form:
#   az acr build -r korenetsacr -f Infrastructure/migration-runner/Dockerfile \
#       -t korenet/migration-runner:<tag> .
# For large local trees use ACR remote source / task build against the pushed
# commit instead of packing the local checkout, while preserving this same
# complete-root context contract.
# The runner executes 'dotnet ef database update' for every project in
# EF_PROJECTS and applies SQL/Python scripts discovered under SCRIPTS_DIR,
# which defaults to /app/korenet - the repo root baked here. Without this the
# runner finds no projects and vacuously reports success.
COPY . /app/korenet

# Runner entrypoint lives outside the baked tree at a stable path.
COPY Infrastructure/migration-runner/migration_runner.py /app/migration_runner.py
RUN chmod +x /app/migration_runner.py

EXPOSE 8080 9090

CMD ["python3", "/app/migration_runner.py"]
