FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 8080

# Install debugging tools
RUN apt-get update && apt-get install -y \
    curl \
    wget \
    netcat-openbsd \
    dnsutils \
    iputils-ping \
    && rm -rf /var/lib/apt/lists/*

# Install grpcurl for gRPC debugging
RUN curl -sSL "https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz" | tar -xz -C /usr/local/bin

# Set environment variables for .NET
ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false
ENV ASPNETCORE_HTTP_PORTS=8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy all project files first for restore
COPY ["KoreNet.API/KoreNet.API.csproj", "KoreNet.API/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.Shared/KoreNet.Shared.csproj", "KoreNet.Shared/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Stablecoin.Module/Stablecoin.Module.csproj", "Stablecoin.Module/"]
COPY ["LICK.Module/LICK.Module.csproj", "LICK.Module/"]
COPY ["KoreSettlement.Module/KoreSettlement.Module.csproj", "KoreSettlement.Module/"]
COPY ["KoreVault.Module/KoreVault.Module.csproj", "KoreVault.Module/"]
COPY ["KoreVault.Master/KoreVault.Master.csproj", "KoreVault.Master/"]
COPY ["KoreVaultDAO.Module/KoreVaultDAO.Module.csproj", "KoreVaultDAO.Module/"]
COPY ["KoreNet.Data/KoreNet.Data.csproj", "KoreNet.Data/"]
COPY ["KoreRouter.Module/KoreRouter.Module.csproj", "KoreRouter.Module/"]
COPY ["KoreLedger.Module/KoreLedger.Module.csproj", "KoreLedger.Module/"]
COPY ["KoreTunnel.Module/KoreTunnel.Module.csproj", "KoreTunnel.Module/"]
COPY ["KoreReconcile.Core/KoreReconcile.Core.csproj", "KoreReconcile.Core/"]
COPY ["KoreReconcile.Data/KoreReconcile.Data.csproj", "KoreReconcile.Data/"]
COPY ["KoreReconcile.Services/KoreReconcile.Services.csproj", "KoreReconcile.Services/"]
COPY ["Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj", "Sentinel.LedgerFinality/"]
COPY ["UCC.Module/UCC.Module.csproj", "UCC.Module/"]
COPY ["ULL.Module/ULL.Module.csproj", "ULL.Module/"]
COPY ["Treasury.Module/Treasury.Module.csproj", "Treasury.Module/"]
COPY ["Escrow.Module/Escrow.Module.csproj", "Escrow.Module/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]
COPY ["src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Application/KoreNet.Payments.SA.Application.csproj", "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Application/"]
COPY ["src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Core/KoreNet.Payments.SA.Core.csproj", "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Core/"]
COPY ["src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/KoreNet.Payments.SA.Infrastructure.csproj", "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.Cases/KoreNet.Cases.Application/KoreNet.Cases.Application.csproj", "src/modules/KoreNet.Cases/KoreNet.Cases.Application/"]
COPY ["src/modules/KoreNet.Cases/KoreNet.Cases.Core/KoreNet.Cases.Core.csproj", "src/modules/KoreNet.Cases/KoreNet.Cases.Core/"]
COPY ["src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Application/KoreNet.Channel.SA.Application.csproj", "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Application/"]
COPY ["src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Core/KoreNet.Channel.SA.Core.csproj", "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Core/"]
COPY ["src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Infrastructure/KoreNet.Channel.SA.Infrastructure.csproj", "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Application/KoreNet.Compliance.SA.Application.csproj", "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Application/"]
COPY ["src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Core/KoreNet.Compliance.SA.Core.csproj", "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Core/"]
COPY ["src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Infrastructure/KoreNet.Compliance.SA.Infrastructure.csproj", "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Infrastructure/"]

# Restore all projects
RUN dotnet restore "KoreNet.API/KoreNet.API.csproj"

# Copy all source code
COPY . .

# Build Common.Fabric and Fabric.Data first (required dependencies)
WORKDIR "/src/Common.Fabric"
RUN dotnet build "Common.Fabric.csproj" -c Release

WORKDIR "/src/Fabric.Data"
RUN dotnet build "Fabric.Data.csproj" -c Release

# Build the API (modules will be built as dependencies if needed)
WORKDIR "/src/KoreNet.API"
RUN dotnet build "KoreNet.API.csproj" -c Release -o /app/build

FROM build AS publish
# Remove conflicting appsettings.json files from modules to avoid publish conflicts
RUN find /src -mindepth 2 -name "appsettings.json" ! -path "*/KoreNet.API/*" -delete || true
RUN dotnet publish "KoreNet.API.csproj" -c Release -o /app/publish -p:ErrorOnDuplicatePublishOutputFiles=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
