FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Copy restore-shaping files first
COPY Directory.Build.props ./
COPY Directory.Build.targets ./
COPY Directory.Packages.props ./
COPY global.json ./

# Copy project files (including transitive dependencies)
COPY InspectorGadget.Module/InspectorGadget.Module.csproj InspectorGadget.Module/
COPY Common.Fabric/Common.Fabric.csproj Common.Fabric/
COPY Sentinel.Core/Sentinel.Core.csproj Sentinel.Core/
COPY Fabric.Data/Fabric.Data.csproj Fabric.Data/
COPY KoreCardGateway.Module/KoreCardGateway.Module.csproj KoreCardGateway.Module/
COPY RailSync.Module/RailSync.Module.csproj RailSync.Module/
COPY RailSync.Contracts/RailSync.Contracts.csproj RailSync.Contracts/
COPY KoreNet.Common/KoreNet.Common.csproj KoreNet.Common/
COPY src/KoreNet.Messaging/KoreNet.Messaging.csproj src/KoreNet.Messaging/

# Copy proto files needed by Common.Fabric
COPY Fabric.Data/Protos/ Fabric.Data/Protos/
COPY src/KoreNet.AzureSql/Protos/ src/KoreNet.AzureSql/Protos/

# Restore dependencies - use net10.0 framework only (skip android)
RUN dotnet restore InspectorGadget.Module/InspectorGadget.Module.csproj -p:TargetFramework=net10.0

# Copy source code
COPY InspectorGadget.Module/ InspectorGadget.Module/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Sentinel.Core/ Sentinel.Core/
COPY Fabric.Data/ Fabric.Data/
COPY KoreCardGateway.Module/ KoreCardGateway.Module/
COPY RailSync.Module/ RailSync.Module/
COPY RailSync.Contracts/ RailSync.Contracts/
COPY src/KoreNet.Messaging/ src/KoreNet.Messaging/

# Build and publish - explicitly target net10.0 to skip android
WORKDIR /src/InspectorGadget.Module
RUN dotnet publish -c Release -o /app/publish -f net10.0 /p:TargetFramework=net10.0

# Runtime image
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

COPY --from=build /app/publish .

# Set environment variables
ENV ASPNETCORE_ENVIRONMENT=Production

EXPOSE 8080
EXPOSE 50051

ENTRYPOINT ["dotnet", "InspectorGadget.Module.dll"]
