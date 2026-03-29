FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="77.7.7"
WORKDIR /src

COPY src/Sentinel.Krpt.Api/Sentinel.Krpt.Api.csproj src/Sentinel.Krpt.Api/
RUN dotnet restore src/Sentinel.Krpt.Api/Sentinel.Krpt.Api.csproj

COPY src/ src/
RUN dotnet publish src/Sentinel.Krpt.Api/Sentinel.Krpt.Api.csproj -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV SENTINEL_CONFIG_PATH=/app/config/sentinel
ENV SENTINEL_ARTIFACTS_PATH=/app/artifacts

# Create directories for config and artifacts
RUN mkdir -p /app/config/sentinel /app/artifacts/pdfs /app/artifacts/hashes /app/artifacts/exports

COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "Sentinel.Krpt.Api.dll"]
