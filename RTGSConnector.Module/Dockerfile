FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY Directory.Build.props Directory.Build.targets Directory.Packages.props NuGet.config global.json ./
COPY ["RTGSConnector.Module/RTGSConnector.Module.csproj", "RTGSConnector.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
RUN dotnet restore "RTGSConnector.Module/RTGSConnector.Module.csproj"

COPY RTGSConnector.Module/ RTGSConnector.Module/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/
COPY RailSync.Contracts/ RailSync.Contracts/
COPY KoreNet.Sentinel.Contracts/ KoreNet.Sentinel.Contracts/

WORKDIR "/src/RTGSConnector.Module"
RUN dotnet publish "RTGSConnector.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV SERVICE_NAME=rtgs-connector
ENV RTGS_MODE=production

ENTRYPOINT ["dotnet", "RTGSConnector.Module.dll"]
