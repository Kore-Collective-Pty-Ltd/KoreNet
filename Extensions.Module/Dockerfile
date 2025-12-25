FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY Extensions.Module/Extensions.Module.csproj Extensions.Module/
COPY Common.Fabric/Common.Fabric.csproj Common.Fabric/
COPY Directory.Build.props ./

# Restore dependencies
RUN dotnet restore Extensions.Module/Extensions.Module.csproj

# Copy source code
COPY Extensions.Module/ Extensions.Module/
COPY Common.Fabric/ Common.Fabric/

# Build and publish
WORKDIR /src/Extensions.Module
RUN dotnet publish -c Release -o /app/publish --no-restore

# Runtime image
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS runtime
WORKDIR /app

COPY --from=build /app/publish .

EXPOSE 80
EXPOSE 50051

ENTRYPOINT ["dotnet", "Extensions.Module.dll"]
