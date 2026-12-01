FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 8443

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "Directory.Build.targets", "Directory.Packages.props", "NuGet.config", "global.json", ".editorconfig", "./"]
COPY ["CardManagementPortal.Module/CardManagementPortal.Module.csproj", "CardManagementPortal.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
RUN dotnet restore "CardManagementPortal.Module/CardManagementPortal.Module.csproj"
COPY CardManagementPortal.Module/ CardManagementPortal.Module/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/
COPY RailSync.Contracts/ RailSync.Contracts/
COPY KoreNet.Sentinel.Contracts/ KoreNet.Sentinel.Contracts/
WORKDIR /src/CardManagementPortal.Module
RUN dotnet build "CardManagementPortal.Module.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR /src/CardManagementPortal.Module
RUN dotnet publish "CardManagementPortal.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
COPY config/fleet/kcm-upstream-sources.v1.json /app/config/fleet/kcm-upstream-sources.v1.json

# Create wwwroot directory for SPA files
RUN mkdir -p /app/wwwroot

# Add health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "CardManagementPortal.Module.dll"]
