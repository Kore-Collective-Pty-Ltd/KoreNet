FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL org.opencontainers.image.title="KoreNet Banking Module" \
      org.opencontainers.image.version="7.7.7" \
      org.opencontainers.image.vendor="KoreNet Sovereign Stack"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051
USER app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src
COPY ["Banking.Module/Banking.Module.csproj", "Banking.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
RUN dotnet restore "Banking.Module/Banking.Module.csproj"
COPY . .
WORKDIR "/src/Banking.Module"
RUN dotnet build "Banking.Module.csproj" -c ${BUILD_CONFIGURATION} -o /app/build --no-restore

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "Banking.Module.csproj" -c ${BUILD_CONFIGURATION} -o /app/publish /p:UseAppHost=false --no-restore

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production \
    ASPNETCORE_URLS=http://+:8080 \
    ORCHESTRATION_LEVEL=Military \
    NO_STUBS=true \
    NO_MOCKS=true \
    PRODUCTION_MODE=true \
    STRICT_PRODUCTION=true
ENTRYPOINT ["dotnet", "Banking.Module.dll"]
