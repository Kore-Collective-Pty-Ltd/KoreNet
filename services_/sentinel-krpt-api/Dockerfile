FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

COPY src/Sentinel.Krpt.Api/Sentinel.Krpt.Api.csproj src/Sentinel.Krpt.Api/
RUN dotnet restore src/Sentinel.Krpt.Api/Sentinel.Krpt.Api.csproj

COPY src/ src/
RUN dotnet publish src/Sentinel.Krpt.Api/Sentinel.Krpt.Api.csproj -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
LABEL org.opencontainers.image.title="sentinel-krpt-api" \
      org.opencontainers.image.vendor="KoreNet"
WORKDIR /app

ENV ASPNETCORE_HTTP_PORTS=8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV SENTINEL_CONFIG_PATH=/config/sentinel
ENV SENTINEL_ARTIFACTS_PATH=/app/artifacts

# Create non-root user and directories
RUN groupadd -r korenet && useradd -r -g korenet -u 10001 korenet \
    && mkdir -p /config/sentinel /config/krpt /app/artifacts/pdfs /app/artifacts/hashes /app/artifacts/exports \
    && chown -R korenet:korenet /app /config

COPY --from=build --chown=korenet:korenet /app/publish .

USER 10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "Sentinel.Krpt.Api.dll"]
