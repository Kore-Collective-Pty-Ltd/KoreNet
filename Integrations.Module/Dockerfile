FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="77.7.7"
WORKDIR /src

# Copy restore-shaping files first
COPY Directory.Build.props ./
COPY Directory.Build.targets ./
COPY Directory.Packages.props ./
COPY global.json ./

# Copy project files
COPY Integrations.Module/Integrations.Module.csproj Integrations.Module/
COPY Common.Fabric/Common.Fabric.csproj Common.Fabric/
COPY Fabric.Data/Fabric.Data.csproj Fabric.Data/

# Copy proto files needed by Common.Fabric
COPY Fabric.Data/Protos/ Fabric.Data/Protos/

# Restore dependencies
RUN dotnet restore Integrations.Module/Integrations.Module.csproj

# Copy source code
COPY Integrations.Module/ Integrations.Module/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/

# Build and publish
WORKDIR /src/Integrations.Module
RUN dotnet publish -c Release -o /app/publish

# Runtime image
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

COPY --from=build /app/publish .

EXPOSE 80
EXPOSE 50051

ENTRYPOINT ["dotnet", "Integrations.Module.dll"]
