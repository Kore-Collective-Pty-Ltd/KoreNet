FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "Directory.Build.targets", "Directory.Packages.props", "NuGet.config", "./"]
COPY ["Escrow.Module/Escrow.Module.csproj", "Escrow.Module/"]
COPY ["Escrow.Module/packages.lock.json", "Escrow.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Common.Fabric/packages.lock.json", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Fabric.Data/packages.lock.json", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.Common/packages.lock.json", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
COPY ["KoreChain.Validators/packages.lock.json", "KoreChain.Validators/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["RailSync.Contracts/packages.lock.json", "RailSync.Contracts/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["src/KoreNet.Messaging/packages.lock.json", "src/KoreNet.Messaging/"]
# --locked-mode fails the build on graph drift instead of producing an image that
# compiles against one set of assemblies and ships another.
RUN dotnet restore "Escrow.Module/Escrow.Module.csproj" --locked-mode
COPY . .
WORKDIR "/src/Escrow.Module"
RUN dotnet build "Escrow.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Escrow.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
# Patch base-image OS CVEs (e.g. CVE-2026-136270 libc6 2.39-0ubuntu8.12 -> 8.13)
# that the Trivy vulnerability gate enforces on the final stage.
RUN apt-get update && apt-get install -y --only-upgrade libc6 libc-bin && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=financial
ENTRYPOINT ["dotnet", "Escrow.Module.dll"]
