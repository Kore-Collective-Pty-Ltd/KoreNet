FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7" \
      org.opencontainers.image.title="LICK Module" \
      org.opencontainers.image.vendor="KoreNet" \
      org.opencontainers.image.licenses="Proprietary"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

# curl is needed for the HEALTHCHECK instruction
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (UID 10001) — avoids conflict with dotnet base image app user (UID 1000)
RUN groupadd -r korenet && useradd -r -g korenet -u 10001 korenet

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["LICK.Module/LICK.Module.csproj", "LICK.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "LICK.Module/LICK.Module.csproj"
COPY . .
WORKDIR "/src/LICK.Module"
RUN dotnet build "LICK.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "LICK.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_HTTP_PORTS=8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=financial
# Drop to non-root user before process starts
USER 10001
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:8080/health/live || exit 1
ENTRYPOINT ["dotnet", "LICK.Module.dll"]
