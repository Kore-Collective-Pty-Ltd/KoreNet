FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443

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

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy all project files first for restore
COPY ["KoreNet.API/KoreNet.API.csproj", "KoreNet.API/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Stablecoin.Module/Stablecoin.Module.csproj", "Stablecoin.Module/"]
COPY ["LICK.Module/LICK.Module.csproj", "LICK.Module/"]
COPY ["KoreSettlement.Module/KoreSettlement.Module.csproj", "KoreSettlement.Module/"]
COPY ["Morrison.Module/Morrison.Module.csproj", "Morrison.Module/"]
COPY ["KoreNet.Data/KoreNet.Data.csproj", "KoreNet.Data/"]

# Restore all projects
RUN dotnet restore "KoreNet.API/KoreNet.API.csproj"

# Copy all source code
COPY . .

# Build modules with proto files first to generate base classes
WORKDIR "/src/Stablecoin.Module"
RUN dotnet build "Stablecoin.Module.csproj" -c Release --no-restore

WORKDIR "/src/LICK.Module"
RUN dotnet build "LICK.Module.csproj" -c Release --no-restore

WORKDIR "/src/KoreSettlement.Module"
RUN dotnet build "KoreSettlement.Module.csproj" -c Release --no-restore

WORKDIR "/src/Morrison.Module"
RUN dotnet build "Morrison.Module.csproj" -c Release --no-restore

WORKDIR "/src/Fabric.Data"
RUN dotnet build "Fabric.Data.csproj" -c Release --no-restore

# Build Common.Fabric
WORKDIR "/src/Common.Fabric"
RUN dotnet build "Common.Fabric.csproj" -c Release --no-restore

# Finally build the API
WORKDIR "/src/KoreNet.API"
RUN dotnet build "KoreNet.API.csproj" -c Release -o /app/build --no-restore

FROM build AS publish
RUN dotnet publish "KoreNet.API.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
