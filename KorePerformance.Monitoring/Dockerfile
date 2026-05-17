FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Copy project files
COPY ["KorePerformance.Monitoring/KorePerformance.Monitoring.csproj", "KorePerformance.Monitoring/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreSettlement.Module/KoreSettlement.Module.csproj", "KoreSettlement.Module/"]

# Restore dependencies
RUN dotnet restore "KorePerformance.Monitoring/KorePerformance.Monitoring.csproj"

# Copy source code
COPY . .

# Build
WORKDIR "/src/KorePerformance.Monitoring"
RUN dotnet build "KorePerformance.Monitoring.csproj" -c Release -o /app/build

# Publish
FROM build AS publish
RUN dotnet publish "KorePerformance.Monitoring.csproj" -c Release -o /app/publish /p:UseAppHost=false

# Runtime
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=publish /app/publish .

EXPOSE 8080
EXPOSE 9090

ENTRYPOINT ["dotnet", "KorePerformance.Monitoring.dll"]
