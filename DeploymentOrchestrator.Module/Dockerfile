FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["DeploymentOrchestrator.Module/DeploymentOrchestrator.Module.csproj", "DeploymentOrchestrator.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
COPY ["M1TokenDeployment.Module/M1TokenDeployment.Module.csproj", "M1TokenDeployment.Module/"]
COPY ["src/KoreNet.AzureSql/Protos/", "src/KoreNet.AzureSql/Protos/"]
COPY . .
RUN dotnet restore "DeploymentOrchestrator.Module/DeploymentOrchestrator.Module.csproj"
WORKDIR "/src/DeploymentOrchestrator.Module"
RUN dotnet build "DeploymentOrchestrator.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "DeploymentOrchestrator.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
ARG SOURCE_SHA
ENV KORENET_IMAGE_SOURCE_SHA=${SOURCE_SHA}
LABEL org.opencontainers.image.revision=${SOURCE_SHA}
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "DeploymentOrchestrator.Module.dll"]
