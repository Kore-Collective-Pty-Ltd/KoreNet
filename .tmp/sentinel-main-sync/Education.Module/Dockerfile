FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
USER app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src
COPY ["Education.Module/Education.Module.csproj", "Education.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["SovereignEnvelope/SovereignEnvelope.csproj", "SovereignEnvelope/"]
COPY ["ControlPlaneEvents/ControlPlaneEvents.csproj", "ControlPlaneEvents/"]
COPY ["FleetToolsClient/FleetToolsClient.csproj", "FleetToolsClient/"]
RUN dotnet restore "Education.Module/Education.Module.csproj"
COPY . .
WORKDIR "/src/Education.Module"
RUN dotnet build "Education.Module.csproj" -c Release -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "Education.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Education.Module.dll"]
