# JPM Module Dockerfile
# Production-grade container for KoreNet JPM Module
# Version: 7.7.7

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

# Install required packages
RUN apt-get update && apt-get install -y \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src

# Copy project files
COPY ["JPM.Module/JPM.Module.csproj", "JPM.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]

# Restore dependencies
RUN dotnet restore "JPM.Module/JPM.Module.csproj"

# Copy source code
COPY . .

# Build the project
WORKDIR "/src/JPM.Module"
RUN dotnet build "JPM.Module.csproj" -c $BUILD_CONFIGURATION -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "JPM.Module.csproj" -c $BUILD_CONFIGURATION -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

# Set environment variables
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Set user for security
USER app

ENTRYPOINT ["dotnet", "JPM.Module.dll"]

# Labels
LABEL maintainer="Kore Collective Pty Ltd (Reg: 2020/118214/07)"
LABEL version="7.7.7"
LABEL description="KoreNet JPM Module - JPMorgan Chase Bank Integration"
LABEL org.opencontainers.image.source="https://github.com/Kore-Collective-Pty-Ltd/KoreNet"
LABEL org.opencontainers.image.vendor="Kore Collective Pty Ltd"
LABEL org.opencontainers.image.title="KoreNet JPM Module"
LABEL org.opencontainers.image.version="7.7.7"
