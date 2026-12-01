# Build stage
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Copy project files
COPY ["src/KoreNet/KoreNet.csproj", "src/KoreNet/"]
COPY ["src/Kore.Shared/Kore.Shared.csproj", "src/Kore.Shared/"]
COPY ["src/Kore.ISO20022/Kore.ISO20022.csproj", "src/Kore.ISO20022/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["src/KoreNet.Persistence.SqlServer/KoreNet.Persistence.SqlServer.csproj", "src/KoreNet.Persistence.SqlServer/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY ["Directory.Packages.props", "./"]
COPY ["global.json", "./"]
COPY ["NuGet.Config", "./"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/KoreNet.PreGenesisReadiness.Host.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/KoreNet.PreGenesisReadiness.Application.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/KoreNet.PreGenesisReadiness.Infrastructure.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/KoreNet.PreGenesisReadiness.Core.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/"]
COPY ["src/KoreNet.Config/KoreNet.Config.csproj", "src/KoreNet.Config/"]
COPY ["src/KoreNet.Shared.Contracts/KoreNet.Shared.Contracts.csproj", "src/KoreNet.Shared.Contracts/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Host/KoreNet.GenesisFinalization.Host.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Host/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Application/KoreNet.GenesisFinalization.Application.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Application/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/KoreNet.GenesisFinalization.Infrastructure.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Core/KoreNet.GenesisFinalization.Core.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Core/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Host/KoreNet.PostGenesisVerification.Host.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Host/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Application/KoreNet.PostGenesisVerification.Application.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Application/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/KoreNet.PostGenesisVerification.Infrastructure.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Core/KoreNet.PostGenesisVerification.Core.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Core/"]

# Restore dependencies
RUN dotnet restore "src/KoreNet/KoreNet.csproj"

# Copy source code
COPY src/KoreNet/ src/KoreNet/
COPY src/Kore.Shared/ src/Kore.Shared/
COPY src/Kore.ISO20022/ src/Kore.ISO20022/
COPY Common.Fabric/ Common.Fabric/
COPY Fabric.Data/ Fabric.Data/
COPY src/KoreNet.Persistence.SqlServer/ src/KoreNet.Persistence.SqlServer/
COPY KoreNet.Common/ KoreNet.Common/
COPY RailSync.Contracts/ RailSync.Contracts/
COPY src/KoreNet.Config/ src/KoreNet.Config/
COPY src/KoreNet.Shared.Contracts/ src/KoreNet.Shared.Contracts/
COPY src/modules/ src/modules/
COPY src/KoreNet.AzureSql/Protos/ src/KoreNet.AzureSql/Protos/

# Build and publish
WORKDIR /src/src/KoreNet
RUN dotnet publish "KoreNet.csproj" -c Release -o /app/publish /p:UseAppHost=false

# Runtime stage
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

# Install protobuf compiler for runtime proto generation if needed
RUN apt-get update && apt-get install -y protobuf-compiler && rm -rf /var/lib/apt/lists/*

COPY --from=build /app/publish .

# Create logs directory
RUN mkdir -p /app/logs && chmod 777 /app/logs

# Expose ports
EXPOSE 5001 7001

# Set environment variables
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

ENTRYPOINT ["dotnet", "KoreNet.dll"]
