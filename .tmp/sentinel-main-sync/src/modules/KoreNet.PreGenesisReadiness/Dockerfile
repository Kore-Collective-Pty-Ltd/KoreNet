FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
# Shared dependencies
COPY ["src/KoreNet.Persistence.Postgres/KoreNet.Persistence.Postgres.csproj", "src/KoreNet.Persistence.Postgres/"]
# Module projects
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/KoreNet.PreGenesisReadiness.Host.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/KoreNet.PreGenesisReadiness.Application.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/KoreNet.PreGenesisReadiness.Core.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/KoreNet.PreGenesisReadiness.Infrastructure.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/"]
RUN dotnet restore "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/KoreNet.PreGenesisReadiness.Host.csproj"
COPY src/ src/
WORKDIR "/src/src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host"
RUN dotnet build "KoreNet.PreGenesisReadiness.Host.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR "/src/src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host"
RUN dotnet publish "KoreNet.PreGenesisReadiness.Host.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "KoreNet.PreGenesisReadiness.Host.dll"]
