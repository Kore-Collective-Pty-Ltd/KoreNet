FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 8081
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src
COPY ["kore-jpm-gateway-v2.csproj", "."]
RUN dotnet restore "./kore-jpm-gateway-v2.csproj"
COPY . .
WORKDIR "/src/."
RUN dotnet build "./kore-jpm-gateway-v2.csproj" -c $BUILD_CONFIGURATION -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "./kore-jpm-gateway-v2.csproj" -c $BUILD_CONFIGURATION -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080;https://+:8081
ENV ASPNETCORE_ENVIRONMENT=Production
ENV DOTNET_RUNNING_IN_CONTAINER=true

LABEL org.opencontainers.image.title="KoreNet JPM Gateway V2"
LABEL org.opencontainers.image.description="JPMorgan Chase Payment Gateway Integration Service"
LABEL org.opencontainers.image.version="77.7.7"
LABEL org.opencontainers.image.vendor="Kore Collective Pty Ltd"

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "kore-jpm-gateway-v2.dll"]
