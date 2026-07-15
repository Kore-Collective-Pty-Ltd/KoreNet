FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY KoreEcoSystem/repos/KoreMessages/Directory.Build.props KoreEcoSystem/repos/KoreMessages/Directory.Packages.props ./
COPY KoreEcoSystem/repos/KoreMessages/src/KoreMessages.Core/KoreMessages.Core.csproj src/KoreMessages.Core/
COPY KoreEcoSystem/repos/KoreMessages/src/KoreMessages.Api/KoreMessages.Api.csproj src/KoreMessages.Api/
RUN dotnet restore src/KoreMessages.Api/KoreMessages.Api.csproj

COPY KoreEcoSystem/repos/KoreMessages/src/KoreMessages.Core/ src/KoreMessages.Core/
COPY KoreEcoSystem/repos/KoreMessages/src/KoreMessages.Api/ src/KoreMessages.Api/
RUN dotnet publish src/KoreMessages.Api/KoreMessages.Api.csproj \
    --configuration Release \
    --no-restore \
    --output /app/publish \
    /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble-chiseled AS runtime
WORKDIR /app
COPY --from=build --chown=1654:1654 /app/publish ./

USER 1654
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080 \
    DOTNET_EnableDiagnostics=0
ENTRYPOINT ["dotnet", "KoreMessages.Api.dll"]