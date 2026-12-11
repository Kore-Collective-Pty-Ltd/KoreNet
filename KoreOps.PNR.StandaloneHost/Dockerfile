FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY ["NuGet.Config", "./"]
COPY ["KoreOps.PNR.StandaloneHost/KoreOps.PNR.StandaloneHost.csproj", "KoreOps.PNR.StandaloneHost/"]
COPY ["KoreOps.PNR.Module/KoreOps.PNR.Module.csproj", "KoreOps.PNR.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["KoreOps.PNR.StandaloneHost/packages.lock.json", "KoreOps.PNR.StandaloneHost/"]
COPY ["KoreOps.PNR.Module/packages.lock.json", "KoreOps.PNR.Module/"]
COPY ["Common.Fabric/packages.lock.json", "Common.Fabric/"]
COPY ["Fabric.Data/packages.lock.json", "Fabric.Data/"]
COPY ["KoreNet.Common/packages.lock.json", "KoreNet.Common/"]
COPY ["KoreNet.Sentinel.Contracts/packages.lock.json", "KoreNet.Sentinel.Contracts/"]
COPY ["RailSync.Contracts/packages.lock.json", "RailSync.Contracts/"]
RUN dotnet restore "KoreOps.PNR.StandaloneHost/KoreOps.PNR.StandaloneHost.csproj" -p:TreatWarningsAsErrors=false
COPY . .
WORKDIR "/src/KoreOps.PNR.StandaloneHost"
RUN dotnet publish "KoreOps.PNR.StandaloneHost.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreOps.PNR.StandaloneHost.dll"]
