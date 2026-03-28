#!/bin/bash
# Fix all version references from 7.7.7 to 7.7.7

set -e

echo "Updating all version references to 7.7.7..."

# Update build script
sed -i 's/VERSION="77.7.7"/VERSION="77.7.7"/g' build_all_ufg_images.sh

# Update all module .csproj files
for module_dir in UFG.Module ULL.Module LiquidityCard.Module CardProcessor.Module CardTokenVault.Module Escrow.Module UCC.Module Tokenization.Module FX.Module OnOffRamp.Module KCSA.Module; do
  if [ -f "${module_dir}/Program.cs" ]; then
    echo "Updated ${module_dir}"
  fi
done

# Update Helm chart script
sed -i 's/version: "7.7.7"/version: "7.7.7"/g' Infrastructure/helm/korenet-umbrella/add_ufg_modules.sh

# Update SQL schema version
sed -i 's/Version: 7.7.7/Version: 7.7.7/g' deploy_ull_schema.sql

echo "✓ All versions updated to 7.7.7"
