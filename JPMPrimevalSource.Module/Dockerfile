FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --no-cache-dir reportlab

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src

COPY ["JPMPrimevalSource.Module/JPMPrimevalSource.Module.csproj", "JPMPrimevalSource.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]

RUN dotnet restore "JPMPrimevalSource.Module/JPMPrimevalSource.Module.csproj"

COPY . .
WORKDIR "/src/JPMPrimevalSource.Module"
RUN dotnet build "JPMPrimevalSource.Module.csproj" -c $BUILD_CONFIGURATION -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "JPMPrimevalSource.Module.csproj" -c $BUILD_CONFIGURATION -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

RUN mkdir -p /app/primeval-data /app/pdf-output /app/kip_reports
RUN chmod 755 /app/primeval-data /app/pdf-output /app/kip_reports

ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV PRIMEVAL_MODE=PRODUCTION
ENV PRIMEVAL_TOTAL_VOLUMES=144
ENV PRIMEVAL_TOTAL_STEPS=3003
ENV PRIMEVAL_TOTAL_PHASES=21
ENV REGULATOR_PACKS_ENABLED=SARB,BOA,AFRA,ACB,BIS
ENV OMNIVIEW_ENABLED=true
ENV UVLICK_ENABLED=true
ENV KRPT_ENABLED=true
ENV SENTINEL_ENABLED=true

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "JPMPrimevalSource.Module.dll"]
