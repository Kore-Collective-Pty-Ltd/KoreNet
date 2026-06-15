#!/bin/bash
set -e

REPO_ROOT="/home/ubuntu/repos/KoreNet"

echo "=== Fixing all KoreNet Dockerfiles to use repo-relative paths ==="
echo ""

fix_dockerfile() {
    local dockerfile_path="$1"
    local module_name="$2"
    
    if [ ! -f "$dockerfile_path" ]; then
        echo "⚠️  File not found: $dockerfile_path"
        return
    fi
    
    echo "Fixing: $dockerfile_path ($module_name)"
    
    cp "$dockerfile_path" "${dockerfile_path}.bak"
    
    sed -i "s|COPY \[\"${module_name}\.csproj\", \"\./\"\]|COPY [\"${module_name}/${module_name}.csproj\", \"${module_name}/\"]|g" "$dockerfile_path"
    sed -i "s|COPY \[\"\*\.csproj\", \"\./\"\]|COPY [\"${module_name}/${module_name}.csproj\", \"${module_name}/\"]|g" "$dockerfile_path"
    sed -i "s|COPY \[\"\.\.\/Common\.Fabric\/Common\.Fabric\.csproj\", \"Common\.Fabric\/\"\]|COPY [\"Common.Fabric/Common.Fabric.csproj\", \"Common.Fabric/\"]|g" "$dockerfile_path"
    sed -i "s|COPY \[\"\.\.\/Fabric\.Data\/Fabric\.Data\.csproj\", \"Fabric\.Data\/\"\]|COPY [\"Fabric.Data/Fabric.Data.csproj\", \"Fabric.Data/\"]|g" "$dockerfile_path"
    sed -i "s|COPY \[\"\.\.\/KorePulse\.Module\/KorePulse\.Module\.csproj\", \"KorePulse\.Module\/\"\]|COPY [\"KorePulse.Module/KorePulse.Module.csproj\", \"KorePulse.Module/\"]|g" "$dockerfile_path"
    sed -i "s|RUN dotnet restore \"${module_name}/${module_name}\.csproj\"|RUN dotnet restore \"${module_name}/${module_name}.csproj\"|g" "$dockerfile_path"
    sed -i "s|RUN dotnet restore \"\*\.csproj\"|RUN dotnet restore \"${module_name}.csproj\"|g" "$dockerfile_path"
    sed -i "s|RUN dotnet build \"\*\.csproj\"|RUN dotnet build \"${module_name}.csproj\"|g" "$dockerfile_path"
    sed -i "s|RUN dotnet publish \"\*\.csproj\"|RUN dotnet publish \"${module_name}.csproj\"|g" "$dockerfile_path"
    sed -i "s|WORKDIR \"/src/${module_name}\"|WORKDIR \"/src/${module_name}\"|g" "$dockerfile_path"
    
    echo "  ✓ Fixed"
}

fix_dockerfile "$REPO_ROOT/KorePulse.Module/Dockerfile" "KorePulse.Module"
fix_dockerfile "$REPO_ROOT/KoreID.Module/Dockerfile" "KoreID.Module"
fix_dockerfile "$REPO_ROOT/KoreValues.Module/Dockerfile" "KoreValues.Module"
fix_dockerfile "$REPO_ROOT/KoreDoctor.Module/Dockerfile" "KoreDoctor.Module"
fix_dockerfile "$REPO_ROOT/LICK.Module/Dockerfile" "LICK.Module"
fix_dockerfile "$REPO_ROOT/KoreSettlement.Module/Dockerfile" "KoreSettlement.Module"
fix_dockerfile "$REPO_ROOT/Stablecoin.Module/Dockerfile" "Stablecoin.Module"
fix_dockerfile "$REPO_ROOT/Morrison.Module/Dockerfile" "Morrison.Module"
fix_dockerfile "$REPO_ROOT/KCSA.Module/Dockerfile" "KCSA.Module"
fix_dockerfile "$REPO_ROOT/Escrow.Module/Dockerfile" "Escrow.Module"

fix_dockerfile "$REPO_ROOT/UCC.Module/Dockerfile" "UCC.Module"
fix_dockerfile "$REPO_ROOT/OnOffRamp.Module/Dockerfile" "OnOffRamp.Module"
fix_dockerfile "$REPO_ROOT/UFG.Module/Dockerfile" "UFG.Module"
fix_dockerfile "$REPO_ROOT/Tokenization.Module/Dockerfile" "Tokenization.Module"
fix_dockerfile "$REPO_ROOT/CardProcessor.Module/Dockerfile" "CardProcessor.Module"
fix_dockerfile "$REPO_ROOT/CardTokenVault.Module/Dockerfile" "CardTokenVault.Module"
fix_dockerfile "$REPO_ROOT/FX.Module/Dockerfile" "FX.Module"
fix_dockerfile "$REPO_ROOT/ULL.Module/Dockerfile" "ULL.Module"
fix_dockerfile "$REPO_ROOT/LiquidityCard.Module/Dockerfile" "LiquidityCard.Module"
fix_dockerfile "$REPO_ROOT/PaymentReconciliation.Module/Dockerfile" "PaymentReconciliation.Module"
fix_dockerfile "$REPO_ROOT/BitcoinService.Module/Dockerfile" "BitcoinService.Module"
fix_dockerfile "$REPO_ROOT/CryptoHostService.Module/Dockerfile" "CryptoHostService.Module"

echo ""
echo "=== Dockerfile fixing complete ==="
echo "Backup files created with .bak extension"
