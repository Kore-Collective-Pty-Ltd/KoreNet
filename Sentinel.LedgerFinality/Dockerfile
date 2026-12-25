FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY ["Directory.Packages.props", "./"]
COPY ["NuGet.config", "./"]
COPY ["global.json", "./"]
COPY ["Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj", "Sentinel.LedgerFinality/"]
COPY ["Sentinel.LedgerFinality/packages.lock.json", "Sentinel.LedgerFinality/"]
COPY ["Sentinel.Module/Sentinel.Module.csproj", "Sentinel.Module/"]
COPY ["Sentinel.Module/packages.lock.json", "Sentinel.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Common.Fabric/packages.lock.json", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Fabric.Data/packages.lock.json", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.Common/packages.lock.json", "KoreNet.Common/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/packages.lock.json", "KoreNet.Sentinel.Contracts/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["RailSync.Contracts/packages.lock.json", "RailSync.Contracts/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["src/KoreNet.Messaging/packages.lock.json", "src/KoreNet.Messaging/"]
RUN dotnet restore "Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj" --locked-mode
COPY . .
WORKDIR "/src/Sentinel.LedgerFinality"
RUN dotnet build "Sentinel.LedgerFinality.csproj" -c Release -o /app/build --no-restore

FROM build AS publish
RUN dotnet publish "Sentinel.LedgerFinality.csproj" -c Release -o /app/publish /p:UseAppHost=false --no-restore

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV GRPC_PORT=50051
ENV SENTINEL_MODE=LIVE
ENV ESCALATION_HUMAN_GATE=bryan@korenet.cloud
ENTRYPOINT ["dotnet", "Sentinel.LedgerFinality.dll"]
