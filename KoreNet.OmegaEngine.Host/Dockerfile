FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

COPY Directory.Build.props Directory.Build.targets ./
COPY ["KoreNet.OmegaEngine.Host/KoreNet.OmegaEngine.Host.csproj", "KoreNet.OmegaEngine.Host/"]
COPY ["KoreNet.OmegaEngine/KoreNet.OmegaEngine.csproj", "KoreNet.OmegaEngine/"]
COPY ["KoreNet.Governance/KoreNet.Governance.csproj", "KoreNet.Governance/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.Shared/KoreNet.Shared.csproj", "KoreNet.Shared/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
RUN dotnet restore "KoreNet.OmegaEngine.Host/KoreNet.OmegaEngine.Host.csproj"

COPY KoreNet.OmegaEngine.Host/ KoreNet.OmegaEngine.Host/
COPY KoreNet.OmegaEngine/ KoreNet.OmegaEngine/
COPY KoreNet.Governance/ KoreNet.Governance/
COPY Common.Fabric/ Common.Fabric/
COPY Fabric.Data/ Fabric.Data/
COPY KoreNet.Common/ KoreNet.Common/
COPY KoreNet.Shared/ KoreNet.Shared/
COPY RailSync.Contracts/ RailSync.Contracts/
WORKDIR "/src/KoreNet.OmegaEngine.Host"
RUN dotnet publish "KoreNet.OmegaEngine.Host.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.OmegaEngine.Host.dll"]
