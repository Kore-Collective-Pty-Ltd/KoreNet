# Multi-stage: build the app inside the image. The previous single-stage
# Dockerfile expected the build context to BE the publish output directory;
# building from repo source produced an image with no KoreNet.API.dll at all
# (verified live: "application does not exist"). NuGet restores from
# nuget.org only (NuGet.config), so no feed credentials are required.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
# Cosmos 3.46.1 + 3.47.2 collide on identical native publish outputs
# (NETSDK1152, introduced with the 3.47.2 bump). First-resolved wins.
RUN dotnet publish KoreNet.API/KoreNet.API.csproj -c Release -o /out     -p:ErrorOnDuplicatePublishOutputFiles=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
ENV DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1     DOTNET_CLI_TELEMETRY_OPTOUT=1     DOTNET_NOLOGO=1     DOTNET_CLI_HOME=/tmp
LABEL version="7.7.7"
WORKDIR /app
COPY --from=build /out .
EXPOSE 80
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
