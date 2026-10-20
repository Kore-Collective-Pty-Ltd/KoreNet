FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
LABEL version="77.7.38" \
      org.opencontainers.image.title="KoreNet API" \
      org.opencontainers.image.vendor="KoreNet" \
      org.korenet.delivery.profile="omegafinal" \
      org.korenet.branding.profile="omega_full" \
      org.korenet.brand="KoreNet" \
      org.korenet.sovereignty="sovereign" \
      org.opencontainers.image.licenses="Proprietary"
WORKDIR /app
EXPOSE 8080

# curl is needed for the HEALTHCHECK instruction and k8s probe fallback
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (UID 10001) — avoids conflict with dotnet base image app user (UID 1000)
RUN groupadd -r korenet && useradd -r -g korenet -u 10001 korenet

# Set environment variables for .NET
ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false
ENV ASPNETCORE_HTTP_PORTS=8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy all source code at once (ensures all project references resolve correctly)
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY . .
COPY ["MSTeamsNotification.Module/TeamsAgentManifests/", "MSTeamsNotification.Module/TeamsAgentManifests/"]

# Remove stale packages.lock.json files that block restore with version mismatches
RUN find . -name "packages.lock.json" -delete

# Restore all projects (ignore lock files to ensure clean restore)
RUN dotnet restore "KoreNet.API/KoreNet.API.csproj" -p:RestorePackagesWithLockFile=false -p:NuGetAuditMode=direct -p:TreatWarningsAsErrors=false

# Pre-build foundational libraries so their DLLs are available when KoreNet.API builds
WORKDIR "/src/Common.Fabric"
RUN dotnet build "Common.Fabric.csproj" -c Release -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false

WORKDIR "/src/Fabric.Data"
RUN dotnet build "Fabric.Data.csproj" -c Release -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false

# Build the API (no -o flag so dependency DLLs stay in default bin/Release locations)
ARG BUILD_DATE=unknown
WORKDIR "/src/KoreNet.API"
RUN dotnet build "KoreNet.API.csproj" -c Release -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false

FROM build AS publish
# Remove conflicting appsettings.json files from modules to avoid publish conflicts
RUN find /src -mindepth 2 -name "appsettings.json" ! -path "*/KoreNet.API/*" -delete || true
RUN dotnet publish "KoreNet.API.csproj" -c Release -o /app/publish -p:ErrorOnDuplicatePublishOutputFiles=false -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false

FROM base AS final
ARG SOURCE_SHA
LABEL org.opencontainers.image.revision="${SOURCE_SHA}"
ENV KORENET_IMAGE_SOURCE_SHA=${SOURCE_SHA}
WORKDIR /app
COPY --from=publish /app/publish .
COPY --from=build /src/assets/branding/korenation_branding_full_transparent.png /app/wwwroot/branding/omega_full.png
COPY --from=build /src/config /app/config
RUN rm -rf /app/MSTeamsNotification.Module && mkdir -p /app/MSTeamsNotification.Module
COPY --from=build /src/MSTeamsNotification.Module/TeamsAgentManifests/ /app/MSTeamsNotification.Module/TeamsAgentManifests/
# Writable artifact dirs — services generate PDFs/packs under AppContext.BaseDirectory,
# which is root-owned after COPY; pre-create them owned by the runtime uid.
RUN mkdir -p /app/escrow_packs /app/payment_confirmations /app/bond_certificates \
    /app/nostro_documents /app/docs /app/guides /app/playbooks /app/portal \
    /app/registries /app/krpt && chown -R 10001:0 /app
# Drop to non-root user before process starts
USER 10001
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:8080/health/live || exit 1
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
