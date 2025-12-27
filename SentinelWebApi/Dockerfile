FROM mcr.microsoft.com/dotnet/aspnet:9.0.7 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY ["SentinelWebApi/SentinelWebApi.csproj", "SentinelWebApi/"]
COPY ["Sentinel.Core/Sentinel.Core.csproj", "Sentinel.Core/"]

# Restore dependencies
RUN dotnet restore "SentinelWebApi/SentinelWebApi.csproj"

# Copy source code
COPY . .

# Build application
WORKDIR "/src/SentinelWebApi"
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

# Set environment variables for Azure App Service
ENV PORT=80
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:80

ENTRYPOINT ["dotnet", "SentinelWebApi.dll"]
