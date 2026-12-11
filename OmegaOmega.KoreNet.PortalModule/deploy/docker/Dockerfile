# Build stage
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Root build configuration (Directory.Build.props applies ImplicitUsings/Nullable/net10)
COPY ./Directory.Build.props ./Directory.Build.targets ./Directory.Packages.props ./NuGet.config ./global.json ./

# Copy KoreNet shared libraries first
COPY ./KoreNet.Common/KoreNet.Common.csproj ./KoreNet.Common/
COPY ./KoreNet.Shared/KoreNet.Shared.csproj ./KoreNet.Shared/
COPY ./KoreNet.Config/KoreNet.Config.csproj ./KoreNet.Config/
COPY ./KoreNet.Auth/KoreNet.Auth.csproj ./KoreNet.Auth/
COPY ./KoreNet.Governance/KoreNet.Governance.csproj ./KoreNet.Governance/
COPY ./RailSync.Contracts/RailSync.Contracts.csproj ./RailSync.Contracts/
COPY ./Fabric.Data/Fabric.Data.csproj ./Fabric.Data/
COPY ./Common.Fabric/Common.Fabric.csproj ./Common.Fabric/
COPY ./KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj ./KoreNet.Sentinel.Contracts/
COPY ./KoreNet.OmegaEngine/KoreNet.OmegaEngine.csproj ./KoreNet.OmegaEngine/

# Copy OmegaOmega portal projects
COPY ./OmegaOmega.KoreNet.PortalModule/OmegaOmega.KoreNet.sln ./OmegaOmega.KoreNet.PortalModule/
COPY ./OmegaOmega.KoreNet.PortalModule/src/OmegaOmega.KoreNet.Core/OmegaOmega.KoreNet.Core.csproj ./OmegaOmega.KoreNet.PortalModule/src/OmegaOmega.KoreNet.Core/
COPY ./OmegaOmega.KoreNet.PortalModule/src/OmegaOmega.KoreNet.Infrastructure/OmegaOmega.KoreNet.Infrastructure.csproj ./OmegaOmega.KoreNet.PortalModule/src/OmegaOmega.KoreNet.Infrastructure/
COPY ./OmegaOmega.KoreNet.PortalModule/src/OmegaOmega.KoreNet.Portal/OmegaOmega.KoreNet.Portal.csproj ./OmegaOmega.KoreNet.PortalModule/src/OmegaOmega.KoreNet.Portal/
COPY ./OmegaOmega.KoreNet.PortalModule/tests/OmegaOmega.KoreNet.Tests/OmegaOmega.KoreNet.Tests.csproj ./OmegaOmega.KoreNet.PortalModule/tests/OmegaOmega.KoreNet.Tests/

RUN dotnet restore ./OmegaOmega.KoreNet.PortalModule/src/OmegaOmega.KoreNet.Portal/OmegaOmega.KoreNet.Portal.csproj

# Copy all source files
COPY ./KoreNet.Common/ ./KoreNet.Common/
COPY ./KoreNet.Shared/ ./KoreNet.Shared/
COPY ./KoreNet.Config/ ./KoreNet.Config/
COPY ./KoreNet.Auth/ ./KoreNet.Auth/
COPY ./KoreNet.Governance/ ./KoreNet.Governance/
COPY ./RailSync.Contracts/ ./RailSync.Contracts/
COPY ./Fabric.Data/ ./Fabric.Data/
COPY ./Common.Fabric/ ./Common.Fabric/
COPY ./KoreNet.Sentinel.Contracts/ ./KoreNet.Sentinel.Contracts/
COPY ./KoreNet.OmegaEngine/ ./KoreNet.OmegaEngine/
COPY ./src/ ./src/
COPY ./OmegaOmega.KoreNet.PortalModule/ ./OmegaOmega.KoreNet.PortalModule/

RUN dotnet publish ./OmegaOmega.KoreNet.PortalModule/src/OmegaOmega.KoreNet.Portal/OmegaOmega.KoreNet.Portal.csproj -c Release -o /app/publish

# Runtime stage
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080

COPY --from=build /app/publish .

ENTRYPOINT ["dotnet", "OmegaOmega.KoreNet.Portal.dll"]
