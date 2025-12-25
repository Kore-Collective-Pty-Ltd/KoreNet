FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY Integrations.Module/Integrations.Module.csproj Integrations.Module/
COPY Common.Fabric/Common.Fabric.csproj Common.Fabric/
COPY Directory.Build.props ./

# Restore dependencies
RUN dotnet restore Integrations.Module/Integrations.Module.csproj

# Copy source code
COPY Integrations.Module/ Integrations.Module/
COPY Common.Fabric/ Common.Fabric/

# Build and publish
WORKDIR /src/Integrations.Module
RUN dotnet publish -c Release -o /app/publish --no-restore

# Runtime image
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS runtime
WORKDIR /app

COPY --from=build /app/publish .

EXPOSE 80
EXPOSE 50051

ENTRYPOINT ["dotnet", "Integrations.Module.dll"]
