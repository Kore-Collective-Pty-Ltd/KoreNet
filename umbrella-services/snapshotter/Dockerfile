# Umbrella Snapshotter — authoritative signed fleet-state snapshots.
# Continuous mode serves health/read-only operational endpoints; --once executes one CronJob cycle.
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY UmbrellaSnapshotter.csproj ./
RUN dotnet restore --locked-mode || dotnet restore
COPY . ./
RUN dotnet publish UmbrellaSnapshotter.csproj -c Release -o /app/publish --no-restore

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .
USER 1654
ENV ASPNETCORE_URLS=http://+:8080 \
    DOTNET_ENVIRONMENT=Production \
    DASHBOARD_SNAPSHOT_INTERVAL_SECONDS=300 \
    SNAPSHOT_INTERVAL_SECONDS=300
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
  CMD ["dotnet", "UmbrellaSnapshotter.dll", "--healthcheck"]
ENTRYPOINT ["dotnet", "UmbrellaSnapshotter.dll"]
