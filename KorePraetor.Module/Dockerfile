FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KorePraetor.Module/KorePraetor.Module.csproj", "KorePraetor.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["SovereignEnvelope/SovereignEnvelope.csproj", "SovereignEnvelope/"]
COPY ["ControlPlaneEvents/ControlPlaneEvents.csproj", "ControlPlaneEvents/"]
COPY ["FleetToolsClient/FleetToolsClient.csproj", "FleetToolsClient/"]
RUN dotnet restore "KorePraetor.Module/KorePraetor.Module.csproj"
COPY . .
WORKDIR "/src/KorePraetor.Module"
RUN dotnet build "KorePraetor.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KorePraetor.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
# Run as non-root (security: OWASP A05 Security Misconfiguration)
RUN groupadd -r appgroup && useradd -r -g appgroup appuser && chown -R appuser:appgroup /app
USER appuser
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KorePraetor.Module.dll"]
