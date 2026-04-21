#!/bin/bash

echo "🧪 Testing KoreVault Master System Implementation"
echo "================================================="

API_BASE_URL="https://api.korenet.cloud"
MASTER_VAULT_ID="KV-MASTER-EUR-500B"

echo "1. Testing System Status Endpoint..."
curl -X GET "$API_BASE_URL/api/korevaultmaster/system-status" \
  -H "Content-Type: application/json" \
  -w "\nStatus Code: %{http_code}\n\n"

echo "2. Testing Master Vault Initialization..."
curl -X POST "$API_BASE_URL/api/korevaultmaster/initialize-master-vault" \
  -H "Content-Type: application/json" \
  -d '{
    "vaultId": "'$MASTER_VAULT_ID'",
    "seedLiquidity": "500B_EUR",
    "authMethod": "KoreID_T5:biometric+hardware",
    "modules": ["payment", "compliance", "arbitrage", "quantum"],
    "confirmationCode": "3FA8C9D2E1B0"
  }' \
  -w "\nStatus Code: %{http_code}\n\n"

echo "3. Testing SWIFT MT103 Message Processing..."
curl -X POST "$API_BASE_URL/api/korevaultmaster/swift/mt103" \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 5000000.0,
    "currency": "EUR",
    "orderingCustomer": "KOREVAULT MASTER",
    "orderingAddress": "Frankfurt, Germany",
    "orderingInstitution": "KORENETZA",
    "beneficiaryCustomer": "Test Beneficiary Bank",
    "beneficiaryAddress": "Brussels, Belgium",
    "beneficiarySwiftCode": "TESTBEBB",
    "remittanceInformation": "KoreVault Master System Test Transfer",
    "koreId": "TEST-MASTER-001",
    "authorization": "SYSTEM_TEST"
  }' \
  -w "\nStatus Code: %{http_code}\n\n"

echo "4. Testing Quantum Key Rotation Schedule..."
curl -X GET "$API_BASE_URL/api/korevaultmaster/quantum/rotation-schedule" \
  -H "Content-Type: application/json" \
  -w "\nStatus Code: %{http_code}\n\n"

echo "5. Testing Cross-Vault Arbitrage Detection..."
curl -X POST "$API_BASE_URL/api/korevaultmaster/arbitrage/detect-opportunity" \
  -H "Content-Type: application/json" \
  -d '{
    "liquiditySources": ["KV-MASTER-EUR", "KV-NY-USD", "KV-SG-SGD"],
    "triggerConditions": {
      "fxSpread": ">0.25%",
      "liquidityImbalance": ">15%",
      "timeConstraints": "ECB_FX_WINDOW"
    }
  }' \
  -w "\nStatus Code: %{http_code}\n\n"

echo "6. Testing Compliance Validation..."
curl -X POST "$API_BASE_URL/api/korevaultmaster/validate-compliance" \
  -H "Content-Type: application/json" \
  -d '{
    "transactionId": "TEST-TXN-001",
    "amount": 1000000.0,
    "currency": "EUR",
    "jurisdiction": "EU",
    "sourceAccount": "'$MASTER_VAULT_ID'",
    "destinationAccount": "TEST-DEST-001"
  }' \
  -w "\nStatus Code: %{http_code}\n\n"

echo "7. Testing System Validation..."
curl -X POST "$API_BASE_URL/api/korevaultmaster/system/validate?modules=all&compliance=strict" \
  -H "Content-Type: application/json" \
  -w "\nStatus Code: %{http_code}\n\n"

echo "8. Testing Omniversal Manifest..."
curl -X GET "$API_BASE_URL/api/korevaultmaster/omniversal-manifest" \
  -H "Content-Type: application/json" \
  -w "\nStatus Code: %{http_code}\n\n"

echo "✅ KoreVault Master System Testing Complete!"
echo ""
echo "📋 Test Summary:"
echo "   - System Status: API endpoint verification"
echo "   - Master Vault: 500B EUR initialization test"
echo "   - SWIFT Processing: MT103 message generation test"
echo "   - Quantum Security: Key rotation schedule verification"
echo "   - Arbitrage Engine: Cross-vault opportunity detection"
echo "   - Compliance: Multi-jurisdictional validation test"
echo "   - System Validation: Full module verification"
echo "   - Omniversal Manifest: Complete system blueprint"
echo ""
echo "🌐 Production Endpoints:"
echo "   - Master System: https://korevault.korenet.cloud"
echo "   - System Health: https://health.korevault.korenet.cloud/api/v3"
echo "   - Compliance Status: https://compliance.korevault.korenet.cloud/active-checks"
