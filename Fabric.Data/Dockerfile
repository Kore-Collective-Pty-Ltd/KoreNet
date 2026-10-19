FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 50051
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

# Install grpc_health_probe for health checks
RUN curl -sSL "https://github.com/grpc-ecosystem/grpc-health-probe/releases/download/v0.4.24/grpc_health_probe-linux-amd64" -o /bin/grpc_health_probe && \
    chmod +x /bin/grpc_health_probe

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
# Fabric.Host is the service entry point; Fabric.Data is the data library it hosts.
COPY ["Fabric.Host/Fabric.Host.csproj", "Fabric.Host/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreCardGateway.Module/KoreCardGateway.Module.csproj", "KoreCardGateway.Module/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
RUN dotnet restore "Fabric.Host/Fabric.Host.csproj"
COPY . .
WORKDIR "/src/Fabric.Host"
RUN dotnet build "Fabric.Host.csproj" -c Release -o /app/build -p:TreatWarningsAsErrors=false

FROM build AS publish
RUN dotnet publish "Fabric.Host.csproj" -c Release -o /app/publish /p:PublishTrimmed=false -p:TreatWarningsAsErrors=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Fabric.Host.dll"]
