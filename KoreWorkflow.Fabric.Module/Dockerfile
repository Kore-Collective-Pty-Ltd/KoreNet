# Build from the repository root:
#   docker build -f KoreWorkflow.Fabric.Module/Dockerfile -t korenetsacr.azurecr.io/korewf-fabric:<tag> .
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY global.json Directory.Build.props Directory.Packages.props ./
COPY KoreWorkflow.Fabric.Module/KoreWorkflow.Fabric.Module.csproj KoreWorkflow.Fabric.Module/packages.lock.json KoreWorkflow.Fabric.Module/
RUN dotnet restore KoreWorkflow.Fabric.Module/KoreWorkflow.Fabric.Module.csproj --locked-mode
COPY KoreWorkflow.Fabric.Module/ KoreWorkflow.Fabric.Module/
RUN dotnet publish KoreWorkflow.Fabric.Module/KoreWorkflow.Fabric.Module.csproj -c Release -o /app/publish --no-restore /p:UseAppHost=false

# Microsoft.Data.SqlClient needs ICU, so this stays on the full (non-chiseled) aspnet image.
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS final
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production \
    ASPNETCORE_HTTP_PORTS=8080 \
    DOTNET_gcServer=1
EXPOSE 8080
USER 1000
ENTRYPOINT ["dotnet", "KoreWorkflow.Fabric.Module.dll"]
