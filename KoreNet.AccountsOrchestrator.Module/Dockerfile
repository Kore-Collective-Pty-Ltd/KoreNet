FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8081
EXPOSE 50051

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
ENV ASPNETCORE_HTTP_PORTS=8081

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy all project files first for restore
COPY ["KoreNet.AccountsOrchestrator.Module/KoreNet.AccountsOrchestrator.Module.csproj", "KoreNet.AccountsOrchestrator.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]

# Restore all projects
RUN dotnet restore "KoreNet.AccountsOrchestrator.Module/KoreNet.AccountsOrchestrator.Module.csproj"

# Copy all source code
COPY . .

# Build Common.Fabric and Fabric.Data first (required dependencies)
WORKDIR "/src/Common.Fabric"
RUN dotnet build "Common.Fabric.csproj" -c Release

WORKDIR "/src/Fabric.Data"
RUN dotnet build "Fabric.Data.csproj" -c Release

# Build the AccountsOrchestrator module
WORKDIR "/src/KoreNet.AccountsOrchestrator.Module"
RUN dotnet build "KoreNet.AccountsOrchestrator.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.AccountsOrchestrator.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.AccountsOrchestrator.Module.dll"]
