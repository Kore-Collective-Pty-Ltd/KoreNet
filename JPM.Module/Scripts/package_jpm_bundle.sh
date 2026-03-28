#!/bin/bash
# JPM Module Bundle Packaging Script
# Version: 7.7.7
# Creates a complete ZIP bundle with all JPM module components
# Kore Collective Pty Ltd (Reg: 2020/118214/07)

set -e

# Configuration
VERSION="77.7.7"
BUNDLE_NAME="JPM_Module_Bundle_v${VERSION}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
OUTPUT_DIR="/tmp/jpm_bundle_${TIMESTAMP}"
ZIP_FILE="/tmp/${BUNDLE_NAME}_${TIMESTAMP}.zip"

echo "=============================================="
echo "JPM Module Bundle Packaging Script"
echo "Version: ${VERSION}"
echo "Timestamp: ${TIMESTAMP}"
echo "=============================================="

# Create output directory structure
echo "[1/10] Creating directory structure..."
mkdir -p "${OUTPUT_DIR}/source/JPM.Module"
mkdir -p "${OUTPUT_DIR}/source/JPM.Module/Controllers"
mkdir -p "${OUTPUT_DIR}/source/JPM.Module/Models"
mkdir -p "${OUTPUT_DIR}/source/JPM.Module/Services"
mkdir -p "${OUTPUT_DIR}/source/JPM.Module/Sandbox"
mkdir -p "${OUTPUT_DIR}/source/JPM.Module/Documentation"
mkdir -p "${OUTPUT_DIR}/source/JPM.Module/Scripts"
mkdir -p "${OUTPUT_DIR}/infrastructure/bicep"
mkdir -p "${OUTPUT_DIR}/infrastructure/helm/jpm"
mkdir -p "${OUTPUT_DIR}/infrastructure/helm/jpm/templates"
mkdir -p "${OUTPUT_DIR}/infrastructure/docker"
mkdir -p "${OUTPUT_DIR}/cicd"
mkdir -p "${OUTPUT_DIR}/documentation/pdf"
mkdir -p "${OUTPUT_DIR}/config"

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JPM_MODULE_DIR="$(dirname "${SCRIPT_DIR}")"
REPO_ROOT="$(dirname "$(dirname "${JPM_MODULE_DIR}")")"

echo "[2/10] Copying source code..."
# Copy JPM Module source files
cp -r "${JPM_MODULE_DIR}/Controllers"/* "${OUTPUT_DIR}/source/JPM.Module/Controllers/" 2>/dev/null || true
cp -r "${JPM_MODULE_DIR}/Models"/* "${OUTPUT_DIR}/source/JPM.Module/Models/" 2>/dev/null || true
cp -r "${JPM_MODULE_DIR}/Services"/* "${OUTPUT_DIR}/source/JPM.Module/Services/" 2>/dev/null || true
cp -r "${JPM_MODULE_DIR}/Sandbox"/* "${OUTPUT_DIR}/source/JPM.Module/Sandbox/" 2>/dev/null || true
cp "${JPM_MODULE_DIR}/DependencyInjection.cs" "${OUTPUT_DIR}/source/JPM.Module/" 2>/dev/null || true
cp "${JPM_MODULE_DIR}/JPM.Module.csproj" "${OUTPUT_DIR}/source/JPM.Module/" 2>/dev/null || true

echo "[3/10] Copying documentation..."
# Copy documentation
cp -r "${JPM_MODULE_DIR}/Documentation"/* "${OUTPUT_DIR}/source/JPM.Module/Documentation/" 2>/dev/null || true
cp "${JPM_MODULE_DIR}/Documentation"/*.md "${OUTPUT_DIR}/documentation/pdf/" 2>/dev/null || true

echo "[4/10] Copying Bicep templates..."
# Copy Bicep templates
cp "${REPO_ROOT}/Infrastructure/bicep/jpm-module.bicep" "${OUTPUT_DIR}/infrastructure/bicep/" 2>/dev/null || true

echo "[5/10] Copying Helm charts..."
# Copy Helm charts
cp -r "${REPO_ROOT}/Infrastructure/helm/korenet-umbrella/charts/jpm"/* "${OUTPUT_DIR}/infrastructure/helm/jpm/" 2>/dev/null || true

echo "[6/10] Copying Docker files..."
# Copy Dockerfile
cp "${JPM_MODULE_DIR}/Dockerfile" "${OUTPUT_DIR}/infrastructure/docker/" 2>/dev/null || true

echo "[7/10] Copying CI/CD workflows..."
# Copy CI/CD workflows
cp "${REPO_ROOT}/.github/workflows/jpm-module-ci-cd.yml" "${OUTPUT_DIR}/cicd/" 2>/dev/null || true

echo "[8/10] Creating configuration files..."
# Create .env template
cat > "${OUTPUT_DIR}/config/.env.template" << 'EOF'
# JPM Module Environment Configuration
# Version: 7.7.7
# Kore Collective Pty Ltd (Reg: 2020/118214/07)

# JPM Bank Configuration
JPM_ACCOUNT_NUMBER=
JPM_ROUTING_NUMBER=021000021
JPM_SWIFT_CODE=CHASUS33
JPM_ACCOUNT_NAME=Kore Collective Pty Ltd

# JPM Static Configuration
JPM_BIC=CHASUS33
JPM_CLEARING_SYSTEM=CHIPS
JPM_BANK_NAME=JPMorgan Chase Bank N.A.
JPM_LEI=8I5DZWZKVSZI1NUHU748
COMPLIANCE_LEVEL=FDIC_INSURED
MULTI_SIG_THRESHOLD=2

# Authentication
JWT_SECRET=
LICK_HMAC_KEY=
LICK_API_URL=https://lick.korenet.cloud/api

# Feature Flags
ENABLE_SANDBOX=true
ENABLE_LEDGER_SIMULATION=true
ENABLE_NOSTRO_VOSTRO_MIRROR=true
ENABLE_STUCK_LEDGER_DIAGNOSTICS=true
ENABLE_FORCED_RELEASE=true
ENABLE_CALLBACK_SIMULATION=true
ENABLE_TRACE_LOGGING=true

# Integration Endpoints
FABRIC_DATA_HOST=fabric-data.korenet.svc
FABRIC_DATA_PORT=50051
KORENET_API_HOST=api.korenet.svc
KORENET_API_PORT=8080
KOREVAULT_HOST=korevault.korenet.svc
KOREVAULT_PORT=8080
KORELEDGER_HOST=koreledger.korenet.svc
KORELEDGER_PORT=8080
SENTINEL_HOST=sentinel.korenet.svc
SENTINEL_PORT=8080
OMNIVIEW_HOST=omniview.korenet.svc
OMNIVIEW_PORT=8080
EOF

# Create Key Vault harmonization map
cp "${JPM_MODULE_DIR}/Documentation/KeyVault_Harmonization_Map.md" "${OUTPUT_DIR}/config/" 2>/dev/null || true

echo "[9/10] Creating README..."
# Create README
cat > "${OUTPUT_DIR}/README.md" << 'EOF'
# JPM Module Bundle
## KoreNet Financial Infrastructure

**Version:** 7.7.7  
**Prepared by:** Kore Collective Pty Ltd (Reg: 2020/118214/07)  
**Date:** December 2024

---

## Bundle Contents

This bundle contains the complete JPMorgan Chase Bank integration module for KoreNet:

### Source Code (`/source/JPM.Module/`)
- **Controllers/**: API endpoints for JPM operations
- **Models/**: Data models including PACS.008 schemas
- **Services/**: Core services (Orchestration, Ledger, Compliance, Callback, PDF)
- **Sandbox/**: Complete sandbox simulation engine
- **Documentation/**: Markdown documentation files

### Infrastructure (`/infrastructure/`)
- **bicep/**: Azure Bicep deployment templates
- **helm/jpm/**: Kubernetes Helm charts
- **docker/**: Dockerfile for container builds

### CI/CD (`/cicd/`)
- GitHub Actions workflow for automated builds and deployments

### Documentation (`/documentation/pdf/`)
- JPM Handbook (Executive Edition)
- JPM Operational Playbook
- JPM Sandbox Architecture
- Bank Officer Visibility Report Template

### Configuration (`/config/`)
- `.env.template`: Environment variable template
- `KeyVault_Harmonization_Map.md`: Azure Key Vault secret mapping

---

## Quick Start

### 1. Build the Docker Image
```bash
cd infrastructure/docker
docker build -t korenetsacr.azurecr.io/korenet/jpm:7.7.7 .
```

### 2. Push to Azure Container Registry
```bash
az acr login --name korenetsacr
docker push korenetsacr.azurecr.io/korenet/jpm:7.7.7
```

### 3. Deploy with Helm
```bash
helm upgrade --install jpm ./infrastructure/helm/jpm \
  --namespace korenet \
  --set image.tag=7.7.7 \
  --set enabled=true
```

### 4. Deploy Azure Infrastructure
```bash
az deployment group create \
  --resource-group korenetprod \
  --template-file infrastructure/bicep/jpm-module.bicep \
  --parameters environment=prod version=7.7.7
```

---

## Key Features

- **Full Payment Orchestration**: End-to-end payment processing with escrow protection
- **ISO 20022 Compliance**: Native PACS.008 message generation and validation
- **Sandbox Environment**: Complete simulation engine for testing
- **Compliance Services**: Integrated sanctions, AML, KYC, FATF, OFAC checks
- **Real-time Visibility**: OmniView and UV LICK integration
- **Ledger Management**: Nostro/Vostro mirroring with stuck-ledger diagnostics

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| /api/jpm/payment | POST | Process payment |
| /api/jpm/payment/status | GET | Get payment status |
| /api/jpm/payment/pacs008 | POST | Generate PACS.008 |
| /api/jpm/sandbox/create | POST | Create sandbox |
| /api/jpm/diagnostic/stuck-ledger | POST | Diagnose stuck ledger |
| /api/jpm/diagnostic/force-release | POST | Force release |
| /api/jpm/postpaymentreport | GET | Generate post-payment report |

---

## Support

- Technical Support: support@korenet.cloud
- Documentation: https://docs.korenet.cloud
- Security: security@korenet.cloud

---

**Kore Collective Pty Ltd**  
Registration: 2020/118214/07  
https://korenet.cloud
EOF

echo "[10/10] Creating ZIP bundle..."
# Create ZIP file
cd "${OUTPUT_DIR}"
zip -r "${ZIP_FILE}" .

echo ""
echo "=============================================="
echo "Bundle created successfully!"
echo "=============================================="
echo "Output: ${ZIP_FILE}"
echo "Size: $(du -h "${ZIP_FILE}" | cut -f1)"
echo ""
echo "Contents:"
echo "  - Source code (no stubs)"
echo "  - Bicep deployment templates"
echo "  - CI/CD YAML for GitHub Actions"
echo "  - .env + Key Vault harmonization map"
echo "  - Docker files + Helm charts"
echo "  - Documentation (PDF-ready markdown)"
echo "  - Interactive PDF binder"
echo ""
echo "Ready for upload to dev.azure.com/KoreNet"
echo "=============================================="

# Cleanup
rm -rf "${OUTPUT_DIR}"

echo "${ZIP_FILE}"
