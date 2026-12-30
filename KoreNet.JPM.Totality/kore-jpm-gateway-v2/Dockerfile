# Build context: REPOSITORY ROOT (required — project references resolve by
# relative path; matches the GSSC.Module staged-copy convention).
#   docker build -f KoreNet.JPM.Totality/kore-jpm-gateway-v2/Dockerfile .
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 8081
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src
COPY ["Directory.Build.props", "Directory.Build.targets", "Directory.Packages.props", "NuGet.config", "./"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.JPM.Totality/kore-jpm-gateway-v2/kore-jpm-gateway-v2.csproj", "KoreNet.JPM.Totality/kore-jpm-gateway-v2/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
RUN dotnet restore "KoreNet.JPM.Totality/kore-jpm-gateway-v2/kore-jpm-gateway-v2.csproj"
COPY Common.Fabric/ Common.Fabric/
COPY Fabric.Data/ Fabric.Data/
COPY KoreNet.Common/ KoreNet.Common/
COPY KoreNet.JPM.Totality/kore-jpm-gateway-v2/ KoreNet.JPM.Totality/kore-jpm-gateway-v2/
COPY KoreNet.Sentinel.Contracts/ KoreNet.Sentinel.Contracts/
COPY RailSync.Contracts/ RailSync.Contracts/
WORKDIR "/src/KoreNet.JPM.Totality/kore-jpm-gateway-v2"
RUN dotnet build "./kore-jpm-gateway-v2.csproj" -c $BUILD_CONFIGURATION -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "./kore-jpm-gateway-v2.csproj" -c $BUILD_CONFIGURATION -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080;https://+:8081
ENV ASPNETCORE_ENVIRONMENT=Production
ENV DOTNET_RUNNING_IN_CONTAINER=true

LABEL org.opencontainers.image.title="KoreNet JPM Gateway V2"
LABEL org.opencontainers.image.description="JPMorgan Chase Payment Gateway Integration Services"
LABEL org.opencontainers.image.version="7.7.7"
LABEL org.opencontainers.image.vendor="Kore Collective Pty Ltd"

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3     CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "kore-jpm-gateway-v2.dll"]
