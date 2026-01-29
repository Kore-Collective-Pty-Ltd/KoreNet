FROM mcr.microsoft.com/dotnet/aspnet:9.0-noble AS base
LABEL version="7.7.7"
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

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy all project files first for restore
COPY ["KoreNet.API/KoreNet.API.csproj", "KoreNet.API/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Stablecoin.Module/Stablecoin.Module.csproj", "Stablecoin.Module/"]
COPY ["LICK.Module/LICK.Module.csproj", "LICK.Module/"]
COPY ["KoreSettlement.Module/KoreSettlement.Module.csproj", "KoreSettlement.Module/"]
COPY ["KoreVault.Module/KoreVault.Module.csproj", "KoreVault.Module/"]
COPY ["KoreVault.Master/KoreVault.Master.csproj", "KoreVault.Master/"]
COPY ["KoreNet.Data/KoreNet.Data.csproj", "KoreNet.Data/"]
COPY ["UCC.Module/UCC.Module.csproj", "UCC.Module/"]
COPY ["ULL.Module/ULL.Module.csproj", "ULL.Module/"]
COPY ["Treasury.Module/Treasury.Module.csproj", "Treasury.Module/"]
COPY ["Escrow.Module/Escrow.Module.csproj", "Escrow.Module/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]

# Restore all projects
RUN dotnet restore "KoreNet.API/KoreNet.API.csproj"

# Copy all source code
COPY . .

# Build Common.Fabric and Fabric.Data first (required dependencies)
WORKDIR "/src/Common.Fabric"
RUN dotnet build "Common.Fabric.csproj" -c Release

WORKDIR "/src/Fabric.Data"
RUN dotnet build "Fabric.Data.csproj" -c Release

# Build the API (modules will be built as dependencies if needed)
WORKDIR "/src/KoreNet.API"
RUN dotnet build "KoreNet.API.csproj" -c Release -o /app/build

FROM build AS publish
# Remove conflicting appsettings.json files from modules to avoid publish conflicts
RUN find /src -path "*/UCC.Module/appsettings.json" -delete || true
RUN find /src -path "*/ULL.Module/appsettings.json" -delete || true
RUN find /src -path "*/Escrow.Module/appsettings.json" -delete || true
RUN find /src -path "*/Treasury.Module/appsettings.json" -delete || true
RUN find /src -path "*/KoreVault.Module/appsettings.json" -delete || true
RUN find /src -path "*/KoreVault.Master/appsettings.json" -delete || true
RUN find /src -path "*/Stablecoin.Module/appsettings.json" -delete || true
RUN find /src -path "*/LICK.Module/appsettings.json" -delete || true
RUN find /src -path "*/KoreSettlement.Module/appsettings.json" -delete || true
RUN find /src -path "*/Sentinel.Module/appsettings.json" -delete || true
RUN find /src -path "*/Sentinel.LedgerFinality/appsettings.json" -delete || true
RUN find /src -path "*/RailSync.Module/appsettings.json" -delete || true
RUN dotnet publish "KoreNet.API.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
