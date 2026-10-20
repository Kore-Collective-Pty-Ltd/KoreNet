FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY UniversalOnboarding.Module/UniversalOnboarding.Module.csproj UniversalOnboarding.Module/
RUN dotnet restore UniversalOnboarding.Module/UniversalOnboarding.Module.csproj
COPY UniversalOnboarding.Module/ UniversalOnboarding.Module/
RUN dotnet publish UniversalOnboarding.Module/UniversalOnboarding.Module.csproj -c Release -o /app/publish --no-restore

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .
# Requires a Microsoft SQL Server / Azure SQL connection string at runtime:
#   ConnectionStrings__OnboardingSqlDb | KORENET_SQL_CONNECTION_STRING |
#   ONBOARDING_SQL_CONNECTION_STRING
ENTRYPOINT ["dotnet", "UniversalOnboarding.Module.dll"]
