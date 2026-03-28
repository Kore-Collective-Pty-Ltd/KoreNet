# ============================================================================
# KoreNet.JPM.Genesis.Module Dockerfile
# Version: 77.7.7 - Sovereign Genesis Edition
# Military-Grade Sovereign Financial Genesis Infrastructure
# ============================================================================

# Build stage
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="77.7.7"
WORKDIR /src

# Copy solution and project files
COPY ["KoreNet.JPM.Genesis.Module/KoreNet.JPM.Genesis.Module.csproj", "KoreNet.JPM.Genesis.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]

# Restore dependencies
RUN dotnet restore "KoreNet.JPM.Genesis.Module/KoreNet.JPM.Genesis.Module.csproj"

# Copy source code
COPY . .

# Build the application
WORKDIR "/src/KoreNet.JPM.Genesis.Module"
RUN dotnet build "KoreNet.JPM.Genesis.Module.csproj" -c Release -o /app/build

# Publish stage
FROM build AS publish
RUN dotnet publish "KoreNet.JPM.Genesis.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

# Runtime stage
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS final
WORKDIR /app

# Install required system dependencies for PDF generation
RUN apt-get update && apt-get install -y \
    libfontconfig1 \
    libfreetype6 \
    libjpeg62-turbo \
    libpng16-16 \
    libx11-6 \
    libxext6 \
    libxrender1 \
    fontconfig \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN groupadd -r korenet && useradd -r -g korenet korenet

# Create directories for Genesis artifacts
RUN mkdir -p /genesis/volumes /genesis/pdfs /genesis/exports /genesis/previews /genesis/regulators /genesis/flows /genesis/interactive \
    && chown -R korenet:korenet /genesis

# Copy published application
COPY --from=publish /app/publish .

# Set environment variables
ENV ASPNETCORE_URLS=http://+:8080;https://+:8081
ENV ASPNETCORE_ENVIRONMENT=Production
ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV GENESIS_VERSION=77.7.7
ENV GENESIS_MODE=SOVEREIGN
ENV GENESIS_VOLUMES=33
ENV GENESIS_STEPS=333

# Expose ports
EXPOSE 8080
EXPOSE 8081
EXPOSE 50051

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Switch to non-root user
USER korenet

# Set entry point
ENTRYPOINT ["dotnet", "KoreNet.JPM.Genesis.Module.dll"]
