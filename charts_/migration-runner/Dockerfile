FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore
RUN dotnet build -c Release -o /app/build

FROM build AS publish
RUN dotnet publish -c Release -o /app/publish

# fail-closed: refuse to ship an image whose entrypoint assembly was never built
RUN test -f "/app/publish/MigrationRunner.dll" || (echo "BUILD FAILED: /app/publish/MigrationRunner.dll missing - refusing to publish a hollow image" >&2; exit 1)

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_ENVIRONMENT=Production
ENV NO_MOCKS=true
ENV NO_STUBS=true
ENV NO_SIMULATION=true

ENTRYPOINT ["dotnet", "MigrationRunner.dll"]
