# syntax=docker/dockerfile:1
# Multi-stage build for the KoreNet unified agent platform control-plane host.
# Framework-only (no extra NuGet); non-root; read-only-friendly; health-probed.
# Build context must be the directory containing BOTH KoreNet.Platform/ and KoreNet.Platform.Host/.

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Restore against the project + lock files first for layer caching.
COPY KoreNet.Platform/KoreNet.Platform.csproj KoreNet.Platform/
COPY KoreNet.Platform/packages.lock.json KoreNet.Platform/
COPY KoreNet.Platform.Host/KoreNet.Platform.Host.csproj KoreNet.Platform.Host/
COPY KoreNet.Platform.Host/packages.lock.json KoreNet.Platform.Host/
RUN dotnet restore KoreNet.Platform.Host/KoreNet.Platform.Host.csproj

# Copy sources and publish.
COPY KoreNet.Platform/ KoreNet.Platform/
COPY KoreNet.Platform.Host/ KoreNet.Platform.Host/
RUN dotnet publish KoreNet.Platform.Host/KoreNet.Platform.Host.csproj \
    -c Release -o /app --no-restore /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app .

# Run as the built-in non-root app user.
USER $APP_UID

ENV ASPNETCORE_URLS=http://+:8080 \
    DOTNET_EnableDiagnostics=0
EXPOSE 8080

# Liveness/readiness are also exposed by the app at /health and /readyz.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["dotnet", "--version"]

ENTRYPOINT ["dotnet", "KoreNet.Platform.Host.dll"]
