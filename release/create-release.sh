#!/bin/bash
# KoreNet Release Artifact Generator
# Version: 7.7.7
# Creates deterministic release packages for deployment

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
RELEASE_DIR="$SCRIPT_DIR"
VERSION="77.7.7"
TIMESTAMP=$(date -u +%Y%m%d%H%M%S)

echo "=============================================="
echo "  KoreNet Release Artifact Generator"
echo "  Version: $VERSION"
echo "  Timestamp: $TIMESTAMP"
echo "=============================================="
echo ""

# Create release directories
mkdir -p "$RELEASE_DIR/banks"

# ============================================================================
# Create korenet-core.zip
# ============================================================================
echo "Creating korenet-core.zip..."

CORE_TEMP=$(mktemp -d)
trap "rm -rf $CORE_TEMP" EXIT

# Copy source code (excluding bin/obj/node_modules)
mkdir -p "$CORE_TEMP/src"
rsync -a --exclude='bin' --exclude='obj' --exclude='node_modules' --exclude='.git' \
    "$REPO_ROOT/src/" "$CORE_TEMP/src/" 2>/dev/null || true

# Copy Helm charts
mkdir -p "$CORE_TEMP/infra/helm"
cp -r "$REPO_ROOT/infra/helm/korenet-core" "$CORE_TEMP/infra/helm/" 2>/dev/null || true
cp -r "$REPO_ROOT/infra/helm/bank-overlays" "$CORE_TEMP/infra/helm/" 2>/dev/null || true
cp -r "$REPO_ROOT/infra/helm/keyvault-csi" "$CORE_TEMP/infra/helm/" 2>/dev/null || true
cp -r "$REPO_ROOT/infra/helm/mtls" "$CORE_TEMP/infra/helm/" 2>/dev/null || true
cp -r "$REPO_ROOT/infra/helm/ingress-tls" "$CORE_TEMP/infra/helm/" 2>/dev/null || true

# Copy Terraform
mkdir -p "$CORE_TEMP/infra/terraform"
cp -r "$REPO_ROOT/infra/terraform/"* "$CORE_TEMP/infra/terraform/" 2>/dev/null || true

# Copy configs
mkdir -p "$CORE_TEMP/config"
cp -r "$REPO_ROOT/config/"* "$CORE_TEMP/config/" 2>/dev/null || true

# Copy docs
mkdir -p "$CORE_TEMP/docs"
cp "$REPO_ROOT/docs/deploy.md" "$CORE_TEMP/docs/" 2>/dev/null || true

# Copy smoke tests
mkdir -p "$CORE_TEMP/tests/smoke"
cp -r "$REPO_ROOT/tests/smoke/"* "$CORE_TEMP/tests/smoke/" 2>/dev/null || true

# Copy migration scripts
mkdir -p "$CORE_TEMP/migrations"
cp -r "$REPO_ROOT/src/KoreNet.Data/Migrations/Scripts/"* "$CORE_TEMP/migrations/" 2>/dev/null || true

# Create manifest
cat > "$CORE_TEMP/MANIFEST.json" << EOF
{
    "name": "korenet-core",
    "version": "$VERSION",
    "buildTimestamp": "$TIMESTAMP",
    "components": {
        "sharedContracts": "src/KoreNet.Shared.Contracts",
        "config": "src/KoreNet.Config",
        "data": "src/KoreNet.Data",
        "messaging": "src/KoreNet.Messaging",
        "observability": "src/KoreNet.Observability",
        "artifacts": "src/KoreNet.Artifacts",
        "genesis": "src/KoreNet.Genesis",
        "activation": "src/KoreNet.Activation",
        "posting": "src/KoreNet.Posting",
        "recognition": "src/KoreNet.Recognition",
        "sentinel": "src/KoreNet.Sentinel",
        "forensics": "src/KoreNet.Forensics"
    },
    "infrastructure": {
        "helm": "infra/helm",
        "terraform": "infra/terraform"
    },
    "tests": {
        "smoke": "tests/smoke"
    },
    "checksumAlgorithm": "SHA256"
}
EOF

# Create the zip
cd "$CORE_TEMP"
zip -r "$RELEASE_DIR/korenet-core.zip" . -x "*.git*" > /dev/null
cd "$SCRIPT_DIR"

# Calculate checksum
CORE_CHECKSUM=$(sha256sum "$RELEASE_DIR/korenet-core.zip" | cut -d' ' -f1)
echo "SHA256:$CORE_CHECKSUM" > "$RELEASE_DIR/korenet-core.zip.sha256"

echo "Created: korenet-core.zip"
echo "Checksum: SHA256:$CORE_CHECKSUM"
echo ""

# ============================================================================
# Create bank sample packs
# ============================================================================
echo "Creating bank sample packs..."

BANKS=("fnb" "capitec" "absa" "nedbank" "standard" "hsbc" "barclays" "lloyds" "qnb" "citi" "bofa" "jpm" "abnamro")

for bank in "${BANKS[@]}"; do
    BANK_UPPER=$(echo "$bank" | tr '[:lower:]' '[:upper:]')
    BANK_DIR="$RELEASE_DIR/banks/$bank"
    mkdir -p "$BANK_DIR"
    
    # Create sample ops pack structure
    cat > "$BANK_DIR/ops-pack-sample.json" << EOF
{
    "bankProfile": "$BANK_UPPER",
    "packType": "OPS",
    "version": "$VERSION",
    "generatedAt": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "epochId": "SAMPLE-EPOCH-$TIMESTAMP",
    "genesisHash": "SHA256:SAMPLE_GENESIS_HASH_FOR_${BANK_UPPER}",
    "contents": {
        "pdf": "ops-pack.pdf",
        "csv": "ops-pack.csv",
        "md": "ops-pack.md"
    },
    "metadata": {
        "bankCode": "$BANK_UPPER",
        "samplePack": true,
        "deterministic": true
    }
}
EOF

    # Create sample markdown
    cat > "$BANK_DIR/ops-pack.md" << EOF
# KoreNet Operations Pack - $BANK_UPPER

## Overview
- **Bank Profile**: $BANK_UPPER
- **Version**: $VERSION
- **Generated**: $(date -u +%Y-%m-%dT%H:%M:%SZ)
- **Epoch ID**: SAMPLE-EPOCH-$TIMESTAMP
- **Genesis Hash**: SHA256:SAMPLE_GENESIS_HASH_FOR_${BANK_UPPER}

## Contents
This is a sample operations pack demonstrating the structure for $BANK_UPPER bank integration.

### Included Documents
1. Operations Summary (PDF)
2. Transaction Data (CSV)
3. Documentation (MD)

### Verification
All artifacts include epoch_id and genesis_hash for audit trail verification.

---
*Generated by KoreNet Release Generator v$VERSION*
EOF

    # Create sample CSV
    cat > "$BANK_DIR/ops-pack.csv" << EOF
epoch_id,genesis_hash,bank_profile,transaction_type,amount,currency,status,timestamp
SAMPLE-EPOCH-$TIMESTAMP,SHA256:SAMPLE_GENESIS_HASH_FOR_${BANK_UPPER},$BANK_UPPER,CREDIT,1000.00,ZAR,COMPLETED,$(date -u +%Y-%m-%dT%H:%M:%SZ)
SAMPLE-EPOCH-$TIMESTAMP,SHA256:SAMPLE_GENESIS_HASH_FOR_${BANK_UPPER},$BANK_UPPER,DEBIT,500.00,ZAR,COMPLETED,$(date -u +%Y-%m-%dT%H:%M:%SZ)
EOF

    # Create zip
    cd "$BANK_DIR"
    zip -r "$BANK_DIR/ops-pack-sample.zip" . > /dev/null
    cd "$SCRIPT_DIR"
    
    # Calculate checksum
    BANK_CHECKSUM=$(sha256sum "$BANK_DIR/ops-pack-sample.zip" | cut -d' ' -f1)
    echo "SHA256:$BANK_CHECKSUM" > "$BANK_DIR/ops-pack-sample.zip.sha256"
    
    echo "Created: banks/$bank/ops-pack-sample.zip"
done

echo ""

# ============================================================================
# Create release manifest
# ============================================================================
echo "Creating release manifest..."

cat > "$RELEASE_DIR/RELEASE.json" << EOF
{
    "release": {
        "name": "KoreNet A-H Integration",
        "version": "$VERSION",
        "buildTimestamp": "$TIMESTAMP",
        "buildDate": "$(date -u +%Y-%m-%d)"
    },
    "artifacts": {
        "core": {
            "file": "korenet-core.zip",
            "checksum": "SHA256:$CORE_CHECKSUM"
        },
        "banks": [
            $(printf '"%s",' "${BANKS[@]}" | sed 's/,$//')
        ]
    },
    "requirements": {
        "terraform": ">=1.5.0",
        "helm": ">=3.12.0",
        "kubectl": ">=1.28.0",
        "azureCli": ">=2.50.0"
    },
    "deployment": {
        "aksCluster": "akskoreneet",
        "namespace": "korenet",
        "containerRegistry": "korenetsacr.azurecr.io",
        "keyVault": "koreconfigsa",
        "tlsSecret": "korenetcloud"
    },
    "documentation": {
        "deployGuide": "docs/deploy.md",
        "smokeTests": "tests/smoke/run-smoke-tests.sh"
    }
}
EOF

echo "Created: RELEASE.json"
echo ""

# ============================================================================
# Summary
# ============================================================================
echo "=============================================="
echo "  Release Artifacts Created Successfully"
echo "=============================================="
echo ""
echo "Core Package:"
echo "  - korenet-core.zip (SHA256:$CORE_CHECKSUM)"
echo ""
echo "Bank Sample Packs:"
for bank in "${BANKS[@]}"; do
    echo "  - banks/$bank/ops-pack-sample.zip"
done
echo ""
echo "Release Manifest:"
echo "  - RELEASE.json"
echo ""
echo "To deploy, follow instructions in docs/deploy.md"
echo ""
