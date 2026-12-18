FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["CelestialQuantumOrchestrator.Module/CelestialQuantumOrchestrator.Module.csproj", "CelestialQuantumOrchestrator.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "CelestialQuantumOrchestrator.Module/CelestialQuantumOrchestrator.Module.csproj"
COPY . .
WORKDIR "/src/CelestialQuantumOrchestrator.Module"
RUN dotnet build "CelestialQuantumOrchestrator.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "CelestialQuantumOrchestrator.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "CelestialQuantumOrchestrator.Module.dll"]
