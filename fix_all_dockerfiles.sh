#!/bin/bash
# Fix Dockerfiles for all UFG modules to work from within module directory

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
  DOCKERFILE="${MODULE_DIR}/Dockerfile"
  
  echo "Fixing ${DOCKERFILE}..."
  
  # Create corrected Dockerfile that works when building from inside the module directory
  cat > ${DOCKERFILE} << 'EOF'
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 8443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY ["*.csproj", "./"]
COPY ["../Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]

# Restore dependencies
RUN dotnet restore

# Copy source files
COPY . .

# Build
RUN dotnet build "*.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "*.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "MODULE_NAME.Module.dll"]
EOF

  # Replace MODULE_NAME with actual module name
  sed -i "s/MODULE_NAME/${module}/g" ${DOCKERFILE}
  
  echo "✓ Fixed ${DOCKERFILE}"
done

echo ""
echo "✓ All Dockerfiles fixed!"
