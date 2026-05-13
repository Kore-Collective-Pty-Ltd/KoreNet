FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
LABEL version="77.7.38"
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 8080

# Install debugging tools
RUN apt-get update && apt-get install -y \
    curl \
    wget \
    netcat-openbsd \
    dnsutils \
    iputils-ping \
    && rm -rf /var/lib/apt/lists/*

# Install grpcurl for gRPC debugging
RUN curl -sSL "https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz" | tar -xz -C /usr/local/bin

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
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
