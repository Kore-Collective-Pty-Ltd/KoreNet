FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY ["InspectorGadget.Module/InspectorGadget.Module.csproj", "InspectorGadget.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Sentinel.Core/Sentinel.Core.csproj", "Sentinel.Core/"]

# Restore dependencies
RUN dotnet restore "InspectorGadget.Module/InspectorGadget.Module.csproj"

# Copy source code
COPY . .

# Build
WORKDIR "/src/InspectorGadget.Module"
RUN dotnet build "InspectorGadget.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "InspectorGadget.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

# Set environment variables
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "InspectorGadget.Module.dll"]
