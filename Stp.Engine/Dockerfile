# ============================================================================
# Stp.Engine Dockerfile — KoreNet STP transfer/clearing/settlement engine
# ============================================================================

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY Directory.Build.props Directory.Build.targets ./

COPY ["Stp.Engine/Stp.Engine.csproj", "Stp.Engine/"]
COPY ["Stp.Module/Stp.Module.csproj", "Stp.Module/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]

RUN dotnet restore "Stp.Engine/Stp.Engine.csproj"

COPY Stp.Engine/ Stp.Engine/
COPY Stp.Module/ Stp.Module/
COPY src/KoreNet.Messaging/ src/KoreNet.Messaging/
COPY KoreNet.Common/ KoreNet.Common/
WORKDIR "/src/Stp.Engine"
RUN dotnet publish "Stp.Engine.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV DOTNET_RUNNING_IN_CONTAINER=true

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8080/healthz || exit 1

ENTRYPOINT ["dotnet", "Stp.Engine.dll"]
