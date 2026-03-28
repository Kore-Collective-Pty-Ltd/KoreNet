FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["SentinelLiveMonitor.Module/SentinelLiveMonitor.Module.csproj", "SentinelLiveMonitor.Module/"]
COPY ["Sentinel.Core/Sentinel.Core.csproj", "Sentinel.Core/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
RUN dotnet restore "SentinelLiveMonitor.Module/SentinelLiveMonitor.Module.csproj"
COPY . .
WORKDIR "/src/SentinelLiveMonitor.Module"
RUN dotnet build "SentinelLiveMonitor.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "SentinelLiveMonitor.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=sentinel-live-monitor
ENTRYPOINT ["dotnet", "SentinelLiveMonitor.Module.dll"]
