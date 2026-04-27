FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["KoreEcoSystem/repos/GBCC/src/GBCC.Api/GBCC.Api.csproj", "KoreEcoSystem/repos/GBCC/src/GBCC.Api/"]
COPY ["KoreEcoSystem/repos/GBCC/src/GBCC.Core/GBCC.Core.csproj", "KoreEcoSystem/repos/GBCC/src/GBCC.Core/"]
COPY ["KoreEcoSystem/repos/GBCC/Directory.Build.props", "KoreEcoSystem/repos/GBCC/"]
COPY ["KoreEcoSystem/repos/GBCC/Directory.Packages.props", "KoreEcoSystem/repos/GBCC/"]

RUN dotnet restore "KoreEcoSystem/repos/GBCC/src/GBCC.Api/GBCC.Api.csproj"

COPY ["KoreEcoSystem/repos/GBCC/src/GBCC.Api/", "KoreEcoSystem/repos/GBCC/src/GBCC.Api/"]
COPY ["KoreEcoSystem/repos/GBCC/src/GBCC.Core/", "KoreEcoSystem/repos/GBCC/src/GBCC.Core/"]

WORKDIR "/src/KoreEcoSystem/repos/GBCC/src/GBCC.Api"
RUN dotnet build "GBCC.Api.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "GBCC.Api.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "GBCC.Api.dll"]
