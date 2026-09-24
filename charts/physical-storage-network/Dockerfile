FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 80 8080 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore
RUN dotnet build -c Release -o /app/build

FROM build AS publish
RUN dotnet publish -c Release -o /app/publish

# fail-closed: refuse to ship an image whose entrypoint assembly was never built
RUN test -f "/app/publish/PhysicalStorageNetwork.dll" || (echo "BUILD FAILED: /app/publish/PhysicalStorageNetwork.dll missing - refusing to publish a hollow image" >&2; exit 1)

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://0.0.0.0:8080
ENV AI_ENABLED=true
ENV SENTINEL_PERSONAS_ENABLED=true
ENV SNIFFSNIFF_ENABLED=true
ENV HUMMINGBIRD_ENABLED=true
ENV KOREAI_ENABLED=true
ENV DEVINAI_ENABLED=true
ENV MICROSOFT_FABRIC_ENABLED=true
ENV EVENTGRID_ENABLED=true
ENV SIGNALR_ENABLED=true
ENV NVIDIA_AI_ENABLED=true
ENV RTH_FOUNDRY_PROJECT=korenet-ai-models
ENV NO_MOCKS=true
ENV NO_STUBS=true
ENV NO_SIMULATION=true
ENV GRPC_ENABLED=true
ENV HTTP2_ENABLED=true
ENV MTLS_ENABLED=true
ENV TLS_ENABLED=true

ENTRYPOINT ["dotnet", "PhysicalStorageNetwork.dll"]
