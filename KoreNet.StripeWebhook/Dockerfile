FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy project files
COPY ["KoreNet.StripeWebhook/KoreNet.StripeWebhook.csproj", "KoreNet.StripeWebhook/"]
COPY ["KoreNet.API/KoreNet.API.csproj", "KoreNet.API/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]

# Restore dependencies
RUN dotnet restore "KoreNet.StripeWebhook/KoreNet.StripeWebhook.csproj"

# Copy source code
COPY . .

# Remove conflicting appsettings.json from referenced project to avoid publish conflicts
RUN rm -f /src/KoreNet.API/appsettings.json

# Build application
WORKDIR "/src/KoreNet.StripeWebhook"
RUN dotnet build "KoreNet.StripeWebhook.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.StripeWebhook.csproj" -c Release -o /app/publish /p:UseAppHost=false /p:ErrorOnDuplicatePublishOutputFiles=false

FROM base AS final
WORKDIR /app

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Copy published app
COPY --from=publish /app/publish .

# Set ownership and permissions
RUN chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "KoreNet.StripeWebhook.dll"]
