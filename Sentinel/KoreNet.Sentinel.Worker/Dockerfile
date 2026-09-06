FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy project files
COPY ["Sentinel/KoreNet.Sentinel.Worker/KoreNet.Sentinel.Worker.csproj", "Sentinel/KoreNet.Sentinel.Worker/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Fabric.Data/Protos/", "Fabric.Data/Protos/"]

# Restore dependencies
RUN dotnet restore "Sentinel/KoreNet.Sentinel.Worker/KoreNet.Sentinel.Worker.csproj"

# Copy source code
COPY ["Sentinel/KoreNet.Sentinel.Worker/", "Sentinel/KoreNet.Sentinel.Worker/"]
COPY ["KoreNet.Common/", "KoreNet.Common/"]

# Build
WORKDIR "/src/Sentinel/KoreNet.Sentinel.Worker"
RUN dotnet build "KoreNet.Sentinel.Worker.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Sentinel.Worker.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

# Set environment variables
ENV ASPNETCORE_ENVIRONMENT=Production
ENV DOTNET_RUNNING_IN_CONTAINER=true

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "KoreNet.Sentinel.Worker.dll"]
