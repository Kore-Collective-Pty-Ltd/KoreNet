FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080 50060 9090

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy project files
COPY ["UniversalBridges.Service/UniversalBridges.Service.csproj", "UniversalBridges.Service/"]
RUN dotnet restore "UniversalBridges.Service/UniversalBridges.Service.csproj"

# Copy source code
COPY . .
WORKDIR "/src/UniversalBridges.Service"
RUN dotnet build "UniversalBridges.Service.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "UniversalBridges.Service.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

# Security hardening
RUN groupadd -r appuser && useradd -r -g appuser appuser && \
    chown -R appuser:appuser /app
USER appuser

ENTRYPOINT ["dotnet", "UniversalBridges.Service.dll"]
