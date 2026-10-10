FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051
# libgssapi-krb5-2 retained for the legacy Npgsql/Postgres (GSSAPI) provider path;
# the authoritative path is Azure SQL via Microsoft.Data.SqlClient + Entra.
USER root
RUN apt-get update \
	&& apt-get install -y --no-install-recommends libgssapi-krb5-2 \
	&& rm -rf /var/lib/apt/lists/*
USER app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["MicrosoftFabric.Integration.Module/MicrosoftFabric.Integration.Module.csproj", "MicrosoftFabric.Integration.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
RUN dotnet restore "MicrosoftFabric.Integration.Module/MicrosoftFabric.Integration.Module.csproj"
COPY . .
WORKDIR "/src/MicrosoftFabric.Integration.Module"
RUN dotnet build "MicrosoftFabric.Integration.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "MicrosoftFabric.Integration.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=cloud-integration
ENTRYPOINT ["dotnet", "MicrosoftFabric.Integration.Module.dll"]
