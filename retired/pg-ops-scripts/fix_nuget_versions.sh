#!/bin/bash
# Fix NuGet package versions to use available stable versions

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

echo "Fixing NuGet package versions to match available stable versions..."

for module in "${MODULES[@]}"; do
  MODULE_DIR="${module}.Module"
  CSPROJ="${MODULE_DIR}/${module}.Module.csproj"
  
  echo "Fixing ${CSPROJ}..."
  
  # Use stable versions available in NuGet
<<<<<<< origin/main
  sed -i 's/Npgsql.EntityFrameworkCore.PostgreSQL" Version="9.0.9"/Npgsql.EntityFrameworkCore.PostgreSQL" Version="9.0.0"/g' ${CSPROJ}
=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
  sed -i 's/RabbitMQ.Client" Version="6.8.2"/RabbitMQ.Client" Version="6.8.1"/g' ${CSPROJ}
  
  echo "✓ Fixed ${CSPROJ}"
done

echo ""
echo "✓ All package versions updated to stable releases!"
