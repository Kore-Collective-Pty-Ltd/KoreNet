#!/bin/bash
# Fix Program.cs to remove Grpc.Health dependency or add package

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

echo "Fixing Program.cs for all UFG modules..."

for module in "${MODULES[@]}"; do
  MODULE_DIR="${module}.Module"
  
  # Add Grpc.HealthCheck package to csproj
  if ! grep -q "Grpc.HealthCheck" ${MODULE_DIR}/${module}.Module.csproj; then
    sed -i '/<PackageReference Include="Grpc.AspNetCore"/a\    <PackageReference Include="Grpc.HealthCheck" Version="2.65.0" />' ${MODULE_DIR}/${module}.Module.csproj
    echo "✓ Added Grpc.HealthCheck to ${MODULE_DIR}/${module}.Module.csproj"
  fi
done

echo ""
echo "✓ All modules updated!"
