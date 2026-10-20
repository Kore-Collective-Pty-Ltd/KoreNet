FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy project files
COPY ["SentinelWebApi/SentinelWebApi.csproj", "SentinelWebApi/"]
COPY ["Sentinel.Core/Sentinel.Core.csproj", "Sentinel.Core/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]

# Restore dependencies
RUN dotnet restore "SentinelWebApi/SentinelWebApi.csproj"

# Copy source code
COPY . .

# Build application
WORKDIR "/src/SentinelWebApi"
RUN dotnet build "SentinelWebApi.csproj" -c Release -o /app/build -p:TreatWarningsAsErrors=false

FROM build AS publish
RUN dotnet publish "SentinelWebApi.csproj" -c Release -o /app/publish /p:UseAppHost=false -p:TreatWarningsAsErrors=false

FROM base AS final
WORKDIR /app

# Create non-root user
RUN groupadd -r sentinel && useradd -r -g sentinel sentinel

# Copy published application
COPY --from=publish /app/publish .

# Set ownership and permissions
RUN chown -R sentinel:sentinel /app
USER sentinel

# Set environment variables for Kubernetes
ENV PORT=8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_HTTP_PORTS=8080

ENTRYPOINT ["dotnet", "SentinelWebApi.dll"]
