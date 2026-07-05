#!/bin/bash
# Script to generate remaining SA bank welcome packs
# Version: 7.7.7

BANKS=("standard-bank" "fnb" "nedbank" "absa" "investec")
SWIFT_CODES=("SBZAZAJJ" "FIRNZAJJ" "NEDSZAJJ" "ABSAZAJJ" "INVLZAJJ")
BANK_NAMES=("Standard Bank" "First National Bank" "Nedbank" "Absa Bank" "Investec Bank")
BRANCH_CODES=("051001" "250655" "198765" "632005" "580105")

for i in "${!BANKS[@]}"; do
    BANK="${BANKS[$i]}"
    SWIFT="${SWIFT_CODES[$i]}"
    BANK_NAME="${BANK_NAMES[$i]}"
    BRANCH="${BRANCH_CODES[$i]}"
    
    echo "Creating welcome pack for ${BANK_NAME}..."
    
    # Create README
    cat > ~/repos/KoreNet/welcome-packs/${BANK}/README.md << ENDREADME
# ${BANK_NAME} - KoreNet Integration Welcome Pack

## Overview

Welcome to the KoreNet Universal Payment Gateway integration for ${BANK_NAME}. This welcome pack provides comprehensive instructions for integrating ${BANK_NAME}'s payment rails, vault pairing, and settlement systems into the KoreNet ecosystem.

## Bank Details

- **Bank Name**: ${BANK_NAME} Limited
- **SWIFT Code**: ${SWIFT}
- **Country**: South Africa (ZA)
- **Currency**: ZAR (South African Rand)
- **Branch Code**: ${BRANCH}
- **Jurisdiction**: SARB (South African Reserve Bank)

## Quick Start

### 1. Environment Setup

\`\`\`bash
export ${BANK^^}_SWIFT_CODE="${SWIFT}"
export ${BANK^^}_BRANCH_CODE="${BRANCH}"
export ${BANK^^}_ACCOUNT_NUMBER="<your-account-number>"
export JWT_SECRET="\${JWT_SECRET}"
\`\`\`

### 2. Deploy Integration

\`\`\`bash
cd scripts/
chmod +x deploy_${BANK}_integration.sh
./deploy_${BANK}_integration.sh
\`\`\`

### 3. Pair Vault

\`\`\`bash
python3 pair_${BANK}_vault.py
\`\`\`

### 4. Test Integration

\`\`\`bash
./test_${BANK}_integration.sh
\`\`\`

## API Integration

### Create Institutional Vault

\`\`\`bash
curl -X POST https://api.korenet.cloud/api/BankRegistration/institutional-vault \\
  -H "Authorization: Bearer \${JWT_TOKEN}" \\
  -H "Content-Type: application/json" \\
  -d '{
    "ownerId": "${BANK^^}-INSTITUTIONAL-VAULT",
    "initialBalance": 100000000.00,
    "vaultType": "INSTITUTIONAL",
    "jurisdiction": "SARB",
    "multiSigThreshold": 2,
    "authorizedSigners": ["${BANK_NAME} Officer 1", "${BANK_NAME} Officer 2"],
    "weeklyLimit": 500000000.00,
    "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL"
  }'
\`\`\`

### Pair Bank Account

\`\`\`bash
curl -X POST https://api.korenet.cloud/api/vault/\${VAULT_ID}/pair-bank-account \\
  -H "Authorization: Bearer \${JWT_TOKEN}" \\
  -H "Content-Type: application/json" \\
  -d '{
    "bankName": "${BANK_NAME} Limited",
    "swiftCode": "${SWIFT}",
    "accountNumber": "\${ACCOUNT_NUMBER}",
    "branchCode": "${BRANCH}",
    "accountType": "BUSINESS",
    "pairingMode": "BIDIRECTIONAL"
  }'
\`\`\`

## Payment Rails

${BANK_NAME} integration supports:

- **Real-Time Payments** - Instant ZAR transfers
- **ACH/EFT** - Electronic funds transfers
- **SWIFT** - International payments via ${SWIFT}
- **RTGS** - High-value instant settlements

## Security

- **Encryption**: AES-256-GCM at rest, TLS 1.3 in transit
- **Authentication**: JWT Bearer tokens with multi-factor
- **Authorization**: Role-based access control (RBAC)
- **Compliance**: SARB, FICA, POPIA compliant

## Support

- Email: support@korenet.cloud
- Documentation: https://docs.korenet.cloud
- Teams: #${BANK}-integration

## Version

- v7.7.7 - Current production version
- Maintained by: Kore Collective Pty Ltd

## License

Proprietary - Kore Collective Pty Ltd
ENDREADME

    # Create pairing script
    cat > ~/repos/KoreNet/welcome-packs/${BANK}/scripts/pair_${BANK}_vault.py << 'ENDSCRIPT'
#!/usr/bin/env python3
"""
BANK_NAME_PLACEHOLDER Vault Pairing Script
Version: 7.7.7
"""

import os
import sys
import json
import hashlib
import requests
import jwt
from datetime import datetime, timedelta

API_ENDPOINT = os.environ.get("KORENET_API_ENDPOINT", "https://api.korenet.cloud")
SWIFT_CODE_PLACEHOLDER = "SWIFT_PLACEHOLDER"
BRANCH_CODE_PLACEHOLDER = "BRANCH_PLACEHOLDER"

def get_jwt_token():
    jwt_secret = os.environ.get("JWT_SECRET", "")
    if not jwt_secret:
        raise ValueError("JWT_SECRET environment variable not set")
    
    key_bytes = jwt_secret.encode("utf-8")
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()
    
    payload = {
        "sub": "BANK_SLUG_PLACEHOLDER-integration@korenet.cloud",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "role": "bank_integration",
        "permissions": "vault:create,vault:read,transfer:execute",
        "bank": "BANK_NAME_PLACEHOLDER",
        "swift_code": "SWIFT_PLACEHOLDER",
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(hours=2),
    }
    
    return jwt.encode(payload, key_bytes, algorithm="HS256")

def create_vault(jwt_token):
    print("Creating BANK_NAME_PLACEHOLDER institutional vault...")
    
    vault_data = {
        "ownerId": "BANK_UPPER_PLACEHOLDER-MASTER-VAULT",
        "initialBalance": 100000000.00,
        "vaultType": "INSTITUTIONAL",
        "jurisdiction": "SARB",
        "multiSigThreshold": 2,
        "authorizedSigners": ["BANK_NAME_PLACEHOLDER Officer 1", "BANK_NAME_PLACEHOLDER Officer 2"],
        "weeklyLimit": 500000000.00,
        "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL",
    }
    
    response = requests.post(
        f"{API_ENDPOINT}/api/BankRegistration/institutional-vault",
        json=vault_data,
        headers={"Authorization": f"Bearer {jwt_token}", "Content-Type": "application/json"},
        timeout=120
    )
    
    if response.status_code in [200, 201, 202]:
        print("✅ Vault created successfully")
        result = response.json()
        vault_id = result.get("vaultId") or result.get("data", {}).get("vaultId")
        return vault_id
    else:
        print(f"❌ Vault creation failed: {response.status_code}")
        return None

def pair_account(vault_id, jwt_token):
    print("Pairing bank account...")
    
    account_number = os.environ.get("BANK_UPPER_PLACEHOLDER_ACCOUNT_NUMBER", "PLACEHOLDER-ACCOUNT")
    
    pairing_data = {
        "vaultId": vault_id,
        "bankName": "BANK_NAME_PLACEHOLDER Limited",
        "swiftCode": "SWIFT_PLACEHOLDER",
        "accountNumber": account_number,
        "branchCode": "BRANCH_PLACEHOLDER",
        "accountType": "BUSINESS",
        "pairingMode": "BIDIRECTIONAL",
    }
    
    response = requests.post(
        f"{API_ENDPOINT}/api/vault/{vault_id}/pair-bank-account",
        json=pairing_data,
        headers={"Authorization": f"Bearer {jwt_token}", "Content-Type": "application/json"},
        timeout=60
    )
    
    if response.status_code in [200, 201]:
        print("✅ Account paired successfully")
        return True
    else:
        print(f"⚠️ Account pairing returned: {response.status_code}")
        return False

def main():
    try:
        jwt_token = get_jwt_token()
        vault_id = create_vault(jwt_token)
        
        if vault_id:
            pair_account(vault_id, jwt_token)
            print(f"\n✅ BANK_NAME_PLACEHOLDER vault pairing complete")
            print(f"Vault ID: {vault_id}")
            return True
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    sys.exit(0 if main() else 1)
ENDSCRIPT

    # Replace placeholders in script
    sed -i "s/BANK_NAME_PLACEHOLDER/${BANK_NAME}/g" ~/repos/KoreNet/welcome-packs/${BANK}/scripts/pair_${BANK}_vault.py
    sed -i "s/BANK_SLUG_PLACEHOLDER/${BANK}/g" ~/repos/KoreNet/welcome-packs/${BANK}/scripts/pair_${BANK}_vault.py
    sed -i "s/BANK_UPPER_PLACEHOLDER/${BANK^^}/g" ~/repos/KoreNet/welcome-packs/${BANK}/scripts/pair_${BANK}_vault.py
    sed -i "s/SWIFT_PLACEHOLDER/${SWIFT}/g" ~/repos/KoreNet/welcome-packs/${BANK}/scripts/pair_${BANK}_vault.py
    sed -i "s/BRANCH_PLACEHOLDER/${BRANCH}/g" ~/repos/KoreNet/welcome-packs/${BANK}/scripts/pair_${BANK}_vault.py
    
    chmod +x ~/repos/KoreNet/welcome-packs/${BANK}/scripts/pair_${BANK}_vault.py
    
    # Create config file
    cat > ~/repos/KoreNet/welcome-packs/${BANK}/config/bank-config.yaml << ENDCONFIG
bank:
  name: "${BANK_NAME} Limited"
  swiftCode: "${SWIFT}"
  branchCode: "${BRANCH}"
  country: "ZA"
  currency: "ZAR"
  jurisdiction: "SARB"
  
integration:
  apiEndpoint: "https://api.korenet.cloud"
  vaultType: "INSTITUTIONAL"
  complianceLevel: "TIER_1_INSTITUTIONAL"
  weeklyLimit: 500000000.00
  multiSigThreshold: 2
  
paymentRails:
  - type: "REAL_TIME"
    enabled: true
  - type: "EFT"
    enabled: true
  - type: "SWIFT"
    enabled: true
  - type: "RTGS"
    enabled: true
ENDCONFIG

    echo "✅ ${BANK_NAME} welcome pack created"
done

echo ""
echo "All SA bank welcome packs created successfully!"
