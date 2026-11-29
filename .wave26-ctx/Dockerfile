# KoreNet.API monolith - wave-27 rebuild (deploy-resume 2026-11-27)
# Base pinned to net10 runtime: csproj targets net10.0; dependabot bump to
# dotnet/aspnet:11.0 broke roll-forward (app requires 10.0.0 runtime).
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "KoreNet.API/KoreNet.API.csproj"
RUN dotnet publish "KoreNet.API/KoreNet.API.csproj" -c Release -o /app/publish     /p:UseAppHost=false /p:ErrorOnDuplicatePublishOutputFiles=false     && rm -f /app/publish/global.json

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .
RUN groupadd -r korenet && useradd --no-log-init -r -g korenet korenet
USER korenet
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
