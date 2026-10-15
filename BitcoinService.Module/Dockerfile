FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Copy restore-shaping files first
COPY Directory.Build.props ./
COPY Directory.Build.targets ./
COPY Directory.Packages.props ./
COPY global.json ./

# Copy project files
COPY BitcoinService.Module/BitcoinService.Module.csproj BitcoinService.Module/
COPY Common.Fabric/Common.Fabric.csproj Common.Fabric/
COPY Fabric.Data/Fabric.Data.csproj Fabric.Data/
COPY RailSync.Contracts/RailSync.Contracts.csproj RailSync.Contracts/
COPY KoreNet.Common/KoreNet.Common.csproj KoreNet.Common/

# Copy proto files needed by Common.Fabric
COPY Fabric.Data/Protos/ Fabric.Data/Protos/
COPY src/KoreNet.AzureSql/Protos/ src/KoreNet.AzureSql/Protos/

# Restore dependencies
RUN dotnet restore BitcoinService.Module/BitcoinService.Module.csproj

# Copy source code
COPY BitcoinService.Module/ BitcoinService.Module/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/
COPY RailSync.Contracts/ RailSync.Contracts/

# Build and publish
WORKDIR /src/BitcoinService.Module
RUN dotnet publish "BitcoinService.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

# Runtime image
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

COPY --from=build /app/publish .

EXPOSE 80
EXPOSE 50051

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD curl -f http://localhost:80/health || exit 1

ENTRYPOINT ["dotnet", "BitcoinService.Module.dll"]
