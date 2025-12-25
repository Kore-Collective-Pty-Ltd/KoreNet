FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY BitcoinService.Module/BitcoinService.Module.csproj BitcoinService.Module/
COPY Common.Fabric/Common.Fabric.csproj Common.Fabric/
COPY Directory.Build.props ./

# Restore dependencies
RUN dotnet restore BitcoinService.Module/BitcoinService.Module.csproj

# Copy source code
COPY BitcoinService.Module/ BitcoinService.Module/
COPY Common.Fabric/ Common.Fabric/

# Build and publish
WORKDIR /src/BitcoinService.Module
RUN dotnet publish -c Release -o /app/publish

# Runtime image
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS runtime
WORKDIR /app

COPY --from=build /app/publish .

EXPOSE 80
EXPOSE 50051

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD curl -f http://localhost:80/health || exit 1

ENTRYPOINT ["dotnet", "BitcoinService.Module.dll"]
