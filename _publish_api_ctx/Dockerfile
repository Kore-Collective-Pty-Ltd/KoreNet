# Runtime-only image — app pre-published locally (dotnet publish -c Release).
# Mirrors KoreNet.API/Dockerfile base stage: non-root user, curl for probes.
FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble
LABEL version="77.7.41" \
      org.opencontainers.image.title="KoreNet API" \
      org.opencontainers.image.vendor="KoreNet" \
      org.opencontainers.image.licenses="Proprietary"
WORKDIR /app
EXPOSE 8080

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -r korenet && useradd -r -g korenet -u 10001 korenet

ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false
ENV ASPNETCORE_HTTP_PORTS=8080

COPY app/ .
RUN chown -R korenet:korenet /app
USER korenet

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
