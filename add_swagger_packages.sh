#!/bin/bash
# Add Swagger packages to all UFG modules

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

echo "Adding Swagger packages to all UFG modules..."

for module in "${MODULES[@]}"; do
  MODULE_DIR="${module}.Module"
  CSPROJ="${MODULE_DIR}/${module}.Module.csproj"
  
  echo "Updating ${CSPROJ}..."
  
  # Add Swashbuckle package if not present
  if ! grep -q "Swashbuckle.AspNetCore" ${CSPROJ}; then
    sed -i '/<PackageReference Include="Grpc.HealthCheck"/a\    <PackageReference Include="Swashbuckle.AspNetCore" Version="6.9.0" />' ${CSPROJ}
    echo "✓ Added Swashbuckle to ${CSPROJ}"
  fi
done

echo ""
echo "✓ All modules updated with Swagger packages!"
