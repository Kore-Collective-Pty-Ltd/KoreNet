#!/bin/bash
# Fix package versions in all UFG module .csproj files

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

echo "Fixing package versions in all UFG modules..."

for module in "${MODULES[@]}"; do
  MODULE_DIR="${module}.Module"
  CSPROJ="${MODULE_DIR}/${module}.Module.csproj"
  
  echo "Fixing ${CSPROJ}..."
  
  # Update package versions to match Common.Fabric dependencies
  sed -i 's/Version="9.0.0"/Version="9.0.9"/g' ${CSPROJ}
  sed -i 's/Version="2.63.0"/Version="2.65.0"/g' ${CSPROJ}
  sed -i 's/Version="6.8.1"/Version="6.8.2"/g' ${CSPROJ}
  sed -i 's/Version="2.8.0"/Version="2.8.16"/g' ${CSPROJ}
  
  echo "✓ Fixed ${CSPROJ}"
done

echo ""
echo "✓ All package versions updated!"
