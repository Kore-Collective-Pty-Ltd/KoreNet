FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
# Npgsql/Postgres GSSAPI (Kerberos) auth requires libgssapi-krb5-2 at runtime.
USER root
RUN apt-get update \
  && apt-get install -y --no-install-recommends libgssapi-krb5-2 \
  && rm -rf /var/lib/apt/lists/*
USER app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src
COPY ["Block07.Module/Block07.Module.csproj", "Block07.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["SovereignEnvelope/SovereignEnvelope.csproj", "SovereignEnvelope/"]
COPY ["ControlPlaneEvents/ControlPlaneEvents.csproj", "ControlPlaneEvents/"]
COPY ["FleetToolsClient/FleetToolsClient.csproj", "FleetToolsClient/"]
RUN dotnet restore "Block07.Module/Block07.Module.csproj"
COPY . .
WORKDIR "/src/Block07.Module"
RUN dotnet build "Block07.Module.csproj" -c Release -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "Block07.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Block07.Module.dll"]
