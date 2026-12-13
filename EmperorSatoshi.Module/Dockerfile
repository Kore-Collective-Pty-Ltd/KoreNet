FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
USER app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Packages.props", "./"]
COPY ["NuGet.config", "./"]
COPY ["global.json", "./"]
COPY ["EmperorSatoshi.Module/EmperorSatoshi.Module.csproj", "EmperorSatoshi.Module/"]
COPY ["EmperorSatoshi.Module/packages.lock.json", "EmperorSatoshi.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Common.Fabric/packages.lock.json", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Fabric.Data/packages.lock.json", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.Common/packages.lock.json", "KoreNet.Common/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["RailSync.Contracts/packages.lock.json", "RailSync.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/packages.lock.json", "KoreNet.Sentinel.Contracts/"]
RUN dotnet restore "EmperorSatoshi.Module/EmperorSatoshi.Module.csproj"
COPY . .
RUN dotnet publish "EmperorSatoshi.Module/EmperorSatoshi.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "EmperorSatoshi.Module.dll"]
