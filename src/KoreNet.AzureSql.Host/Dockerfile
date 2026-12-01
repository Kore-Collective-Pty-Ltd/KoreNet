FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
# 8080 serves HTTP/1.1 health, 8081 serves HTTP/2 gRPC. Kestrel cannot carry
# both on one cleartext port, so they are split.
EXPOSE 8080
EXPOSE 8081

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["src/KoreNet.AzureSql.Host/KoreNet.AzureSql.Host.csproj", "src/KoreNet.AzureSql.Host/"]
COPY ["src/KoreNet.AzureSql/KoreNet.AzureSql.csproj", "src/KoreNet.AzureSql/"]
COPY ["KoreNet.OmegaEngine/KoreNet.OmegaEngine.csproj", "KoreNet.OmegaEngine/"]
COPY ["KoreNet.Governance/KoreNet.Governance.csproj", "KoreNet.Governance/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.Shared/KoreNet.Shared.csproj", "KoreNet.Shared/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
# Repo-root build config — without it the projects lose ImplicitUsings,
# C#14 LangVersion and central package policy and fail to compile.
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY ["Directory.Packages.props", "./"]
RUN dotnet restore "src/KoreNet.AzureSql.Host/KoreNet.AzureSql.Host.csproj"
COPY ["src/KoreNet.AzureSql/", "src/KoreNet.AzureSql/"]
COPY ["src/KoreNet.AzureSql.Host/", "src/KoreNet.AzureSql.Host/"]
COPY ["KoreNet.OmegaEngine/", "KoreNet.OmegaEngine/"]
COPY ["KoreNet.Governance/", "KoreNet.Governance/"]
COPY ["KoreNet.Common/", "KoreNet.Common/"]
COPY ["KoreNet.Shared/", "KoreNet.Shared/"]
COPY ["Common.Fabric/", "Common.Fabric/"]
COPY ["Fabric.Data/", "Fabric.Data/"]
COPY ["RailSync.Contracts/", "RailSync.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/", "KoreNet.Sentinel.Contracts/"]
COPY ["global.json", "./"]
RUN dotnet build "src/KoreNet.AzureSql.Host/KoreNet.AzureSql.Host.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "src/KoreNet.AzureSql.Host/KoreNet.AzureSql.Host.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
# ASPNETCORE_URLS is deliberately unset: it overrides Kestrel:Endpoints and
# would collapse the two ports back onto one, breaking gRPC.
USER $APP_UID
ENTRYPOINT ["dotnet", "KoreNet.AzureSql.Host.dll"]
