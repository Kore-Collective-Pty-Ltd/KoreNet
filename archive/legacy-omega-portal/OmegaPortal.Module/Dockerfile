FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 8443

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["OmegaPortal.Module/OmegaPortal.Module.csproj", "OmegaPortal.Module/"]
RUN dotnet restore "OmegaPortal.Module/OmegaPortal.Module.csproj"
COPY OmegaPortal.Module/ OmegaPortal.Module/
WORKDIR /src/OmegaPortal.Module
RUN dotnet build "OmegaPortal.Module.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR /src/OmegaPortal.Module
RUN dotnet publish "OmegaPortal.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

# Create wwwroot directory for static files
RUN mkdir -p /app/wwwroot

# Add health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "OmegaPortal.Module.dll"]
