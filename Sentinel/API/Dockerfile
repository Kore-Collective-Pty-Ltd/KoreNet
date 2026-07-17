FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.30"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy project files
COPY ["API/SentinelWebApi.csproj", "API/"]
COPY ["Core/Sentinel.Core.csproj", "Core/"]

# Restore dependencies
RUN dotnet restore "API/SentinelWebApi.csproj"

# Copy source code
COPY . .

# Build application
WORKDIR "/src/API"
RUN dotnet build "SentinelWebApi.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "SentinelWebApi.csproj" -c Release -o /app/publish /p:UseAppHost=false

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
