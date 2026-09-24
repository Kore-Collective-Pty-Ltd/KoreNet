FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
WORKDIR /app
EXPOSE 80

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["KoreEcoSystem/repos/RegulatorPacks/src/RegulatorPacks.Service/RegulatorPacks.Service.csproj", "KoreEcoSystem/repos/RegulatorPacks/src/RegulatorPacks.Service/"]
COPY ["KoreEcoSystem/repos/RegulatorPacks/src/RegulatorPacks.Core/RegulatorPacks.Core.csproj", "KoreEcoSystem/repos/RegulatorPacks/src/RegulatorPacks.Core/"]
COPY ["KoreEcoSystem/repos/RegulatorPacks/src/RegulatorPacks.Infrastructure/RegulatorPacks.Infrastructure.csproj", "KoreEcoSystem/repos/RegulatorPacks/src/RegulatorPacks.Infrastructure/"]
COPY ["KoreEcoSystem/repos/RegulatorPacks/Directory.Build.props", "KoreEcoSystem/repos/RegulatorPacks/"]
COPY ["KoreEcoSystem/repos/RegulatorPacks/Directory.Packages.props", "KoreEcoSystem/repos/RegulatorPacks/"]

RUN dotnet restore "KoreEcoSystem/repos/RegulatorPacks/src/RegulatorPacks.Service/RegulatorPacks.Service.csproj"

COPY ["KoreEcoSystem/repos/RegulatorPacks/src/", "KoreEcoSystem/repos/RegulatorPacks/src/"]

WORKDIR "/src/KoreEcoSystem/repos/RegulatorPacks/src/RegulatorPacks.Service"
RUN dotnet build "RegulatorPacks.Service.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "RegulatorPacks.Service.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_ENVIRONMENT=Production

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:80/healthz || exit 1

ENTRYPOINT ["dotnet", "RegulatorPacks.Service.dll"]
