FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Context must be the repository root: the csproj references
# ../../../../KoreNet.Common relative to src/Sentinel.Krpt.Api, i.e.
# <root>/KoreNet.Common. A services/sentinel-krpt-api context cannot reach it.
COPY Directory.Build.props Directory.Build.targets Directory.Packages.props NuGet.config ./
COPY KoreNet.Common/KoreNet.Common.csproj KoreNet.Common/
COPY services/sentinel-krpt-api/src/Sentinel.Krpt.Api/Sentinel.Krpt.Api.csproj services/sentinel-krpt-api/src/Sentinel.Krpt.Api/
RUN dotnet restore services/sentinel-krpt-api/src/Sentinel.Krpt.Api/Sentinel.Krpt.Api.csproj

COPY KoreNet.Common/ KoreNet.Common/
COPY services/sentinel-krpt-api/src/ services/sentinel-krpt-api/src/
RUN dotnet publish services/sentinel-krpt-api/src/Sentinel.Krpt.Api/Sentinel.Krpt.Api.csproj -c Release -o /app/publish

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
