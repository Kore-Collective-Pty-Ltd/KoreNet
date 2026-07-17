#!/bin/bash
# Create Dockerfiles that work when building from repo root

set -e

MODULES=(
  "UFG"
  "ULL"
  "LiquidityCard"
  "CardProcessor"
  "CardTokenVault"
  "Escrow"
  "UCC"
  "Tokenization"
  "FX"
  "OnOffRamp"
  "KCSA"
)

for module in "${MODULES[@]}"; do
  MODULE_DIR="${module}.Module"
  DOCKERFILE="${MODULE_DIR}/Dockerfile.root"
  
  echo "Creating ${DOCKERFILE}..."
  
  cat > ${DOCKERFILE} << 'EOF'
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 8443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy Common.Fabric first
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]

# Copy module project file
COPY ["MODULE_DIR/MODULE_NAME.Module.csproj", "MODULE_DIR/"]

# Restore dependencies
RUN dotnet restore "MODULE_DIR/MODULE_NAME.Module.csproj"

# Copy all source files
COPY ["Common.Fabric/", "Common.Fabric/"]
COPY ["MODULE_DIR/", "MODULE_DIR/"]

# Build
WORKDIR "/src/MODULE_DIR"
RUN dotnet build "MODULE_NAME.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "MODULE_NAME.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "MODULE_NAME.Module.dll"]
EOF

  # Replace placeholders
  sed -i "s/MODULE_NAME/${module}/g" ${DOCKERFILE}
  sed -i "s/MODULE_DIR/${module}.Module/g" ${DOCKERFILE}
  
  echo "✓ Created ${DOCKERFILE}"
done

echo ""
echo "✓ All root Dockerfiles created!"
