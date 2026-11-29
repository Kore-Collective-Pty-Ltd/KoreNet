FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7" \
      org.opencontainers.image.title="KORS Go-Live" \
      org.opencontainers.image.vendor="KoreNet"
WORKDIR /app
EXPOSE 8080

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV ASPNETCORE_HTTP_PORTS=8080
ENV ASPNETCORE_URLS=http://+:8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY . .

RUN find . -name "packages.lock.json" -delete

RUN dotnet restore "KORS.GoLive.Module/KORS.GoLive.Module.csproj" \
    -p:RestorePackagesWithLockFile=false -p:NuGetAuditMode=direct -p:TreatWarningsAsErrors=false

WORKDIR "/src/Common.Fabric"
RUN dotnet build "Common.Fabric.csproj" -c Release \
    -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false

WORKDIR "/src/KORS.GoLive.Module"
RUN dotnet build "KORS.GoLive.Module.csproj" -c Release \
    -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false

FROM build AS publish
RUN find /src -mindepth 2 -name "appsettings.json" ! -path "*/KORS.GoLive.Module/*" -delete || true
WORKDIR "/src/KORS.GoLive.Module"
RUN dotnet publish "KORS.GoLive.Module.csproj" -c Release -o /app/publish \
    -p:ErrorOnDuplicatePublishOutputFiles=false \
    -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:8080/health/live || exit 1
ENTRYPOINT ["dotnet", "KORS.GoLive.Module.dll"]
