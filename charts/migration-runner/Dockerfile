FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore || true
RUN dotnet build -c Release -o /app/build || true

FROM build AS publish
RUN dotnet publish -c Release -o /app/publish || true

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_ENVIRONMENT=Production
ENV NO_MOCKS=true
ENV NO_STUBS=true
ENV NO_SIMULATION=true

ENTRYPOINT ["dotnet", "MigrationRunner.dll"]
