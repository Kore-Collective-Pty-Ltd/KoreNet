# common-fabric host image — owner repair 2026-12-25.
#
# Truthful minimal host. Common.Fabric is a shared library consumed in-process by
# fleet services; this pod never had a real API surface — the previous Dockerfile
# generated a heartbeat-only stub, and an http-echo impostor container answered
# every request (including internet scanner probes for credentials) with a static
# {"status":"healthy"} lie. This host is small and honest: real health endpoints
# and a truthful 501 for everything else, pointing callers at korewf-fabric for
# workflow-fabric APIs. Source lives in Common.Fabric.Host/.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY Common.Fabric.Host/ Common.Fabric.Host/
WORKDIR "/src/Common.Fabric.Host"
RUN dotnet publish "CommonFabricHost.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
ENV ASPNETCORE_HTTP_PORTS=8080
EXPOSE 8080
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "CommonFabricHost.dll"]
