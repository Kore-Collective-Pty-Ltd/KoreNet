# KoreNet Banking API - ASP.NET Core 9.0
# Banking Operations & Correspondent Accounts Service
# Target: bank.korenet.cloud

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

# Set production environment
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy project files and dependencies
COPY ["KoreNet.API/KoreNet.API.csproj", "KoreNet.API/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]

# Restore NuGet packages
RUN dotnet restore "KoreNet.API/KoreNet.API.csproj"

# Copy all source code
COPY . .

# Build the application
WORKDIR "/src/KoreNet.API"
RUN dotnet build "KoreNet.API.csproj" -c Release -o /app/build

# Publish the application
FROM build AS publish
RUN dotnet publish "KoreNet.API.csproj" -c Release -o /app/publish /p:UseAppHost=false /p:ErrorOnDuplicatePublishOutputFiles=false \
    && rm -f /app/publish/global.json

# Final runtime stage
FROM base AS final
WORKDIR /app

# Copy published application
COPY --from=publish /app/publish .

# Copy only sentinel and krpt config files (not the entire config directory)
COPY --from=build /src/config/sentinel ./config/sentinel
COPY --from=build /src/config/krpt ./config/krpt
# Vault pairing configs — required by EmergencyPayrollSovereignController (corridor/status)
COPY --from=build /src/config/vaults ./config/vaults

# Add health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost/health || exit 1

# Create non-root user for security
RUN groupadd -r korenet && useradd --no-log-init -r -g korenet korenet
USER korenet

# Set entrypoint
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
