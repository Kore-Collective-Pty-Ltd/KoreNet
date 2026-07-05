#!/bin/bash
set -euo pipefail


API_ENDPOINT="${KORENET_API_ENDPOINT:-https://api.korenet.cloud}"

echo "=========================================="
echo "SARB Integration Test Suite"
echo "=========================================="

get_jwt_token() {
    if [ -n "${JWT_TOKEN:-}" ]; then
        echo "${JWT_TOKEN}"
    else
        echo "JWT token not found. Please set JWT_TOKEN variable."
        exit 1
    fi
}

JWT_TOKEN=$(get_jwt_token)

test_health_check() {
    echo ""
    echo "Test 1: Health Check"
    echo "--------------------"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" "${API_ENDPOINT}/health/compliance")
    HTTP_CODE=$(echo "${RESPONSE}" | tail -n1)
    BODY=$(echo "${RESPONSE}" | head -n-1)
    
    if [ "${HTTP_CODE}" = "200" ]; then
        echo "✅ Health check passed"
        echo "${BODY}" | jq '.' || echo "${BODY}"
    else
        echo "❌ Health check failed (HTTP ${HTTP_CODE})"
        echo "${BODY}"
    fi
}

test_compliance_status() {
    echo ""
    echo "Test 2: SARB Compliance Status"
    echo "-------------------------------"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" "${API_ENDPOINT}/api/compliance/sarb/status" \
        -H "Authorization: Bearer ${JWT_TOKEN}")
    HTTP_CODE=$(echo "${RESPONSE}" | tail -n1)
    BODY=$(echo "${RESPONSE}" | head -n-1)
    
    if [ "${HTTP_CODE}" = "200" ]; then
        echo "✅ Compliance status retrieved"
        echo "${BODY}" | jq '.' || echo "${BODY}"
    else
        echo "❌ Compliance status failed (HTTP ${HTTP_CODE})"
        echo "${BODY}"
    fi
}

test_create_vault() {
    echo ""
    echo "Test 3: Create SARB Test Vault"
    echo "-------------------------------"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" -X POST "${API_ENDPOINT}/api/BankRegistration/institutional-vault" \
        -H "Authorization: Bearer ${JWT_TOKEN}" \
        -H "Content-Type: application/json" \
        -d '{
            "ownerId": "SARB-TEST-VAULT-'$(date +%s)'",
            "initialBalance": 1000000.00,
            "vaultType": "INSTITUTIONAL",
            "jurisdiction": "SARB",
            "multiSigThreshold": 1,
            "authorizedSigners": ["Test Officer"],
            "weeklyLimit": 10000000.00,
            "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL"
        }')
    HTTP_CODE=$(echo "${RESPONSE}" | tail -n1)
    BODY=$(echo "${RESPONSE}" | head -n-1)
    
    if [ "${HTTP_CODE}" = "200" ] || [ "${HTTP_CODE}" = "201" ]; then
        echo "✅ Test vault created"
        echo "${BODY}" | jq '.' || echo "${BODY}"
        
        VAULT_ID=$(echo "${BODY}" | jq -r '.vaultId // .data.vaultId // empty')
        echo "Vault ID: ${VAULT_ID}"
    else
        echo "❌ Vault creation failed (HTTP ${HTTP_CODE})"
        echo "${BODY}"
    fi
}

test_aml_kyc() {
    echo ""
    echo "Test 4: AML/KYC Verification"
    echo "-----------------------------"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" -X POST "${API_ENDPOINT}/api/compliance/verify-kyc" \
        -H "Authorization: Bearer ${JWT_TOKEN}" \
        -H "Content-Type: application/json" \
        -d '{
            "jurisdiction": "SARB",
            "entityName": "Test Entity",
            "entityType": "CORPORATE",
            "idNumber": "TEST123456789",
            "country": "ZA"
        }')
    HTTP_CODE=$(echo "${RESPONSE}" | tail -n1)
    BODY=$(echo "${RESPONSE}" | head -n-1)
    
    if [ "${HTTP_CODE}" = "200" ]; then
        echo "✅ AML/KYC verification completed"
        echo "${BODY}" | jq '.' || echo "${BODY}"
    else
        echo "⚠️  AML/KYC verification returned (HTTP ${HTTP_CODE})"
        echo "${BODY}"
    fi
}

test_ofac_screening() {
    echo ""
    echo "Test 5: OFAC Sanctions Screening"
    echo "---------------------------------"
    
    RESPONSE=$(curl -s -w "\n%{http_code}" -X POST "${API_ENDPOINT}/api/compliance/ofac-screen" \
        -H "Authorization: Bearer ${JWT_TOKEN}" \
        -H "Content-Type: application/json" \
        -d '{
            "entityName": "Test Entity",
            "country": "ZA",
            "screeningLevel": "ENHANCED"
        }')
    HTTP_CODE=$(echo "${RESPONSE}" | tail -n1)
    BODY=$(echo "${RESPONSE}" | head -n-1)
    
    if [ "${HTTP_CODE}" = "200" ]; then
        echo "✅ OFAC screening completed"
        echo "${BODY}" | jq '.' || echo "${BODY}"
    else
        echo "⚠️  OFAC screening returned (HTTP ${HTTP_CODE})"
        echo "${BODY}"
    fi
}

display_summary() {
    echo ""
    echo "=========================================="
    echo "SARB Integration Test Summary"
    echo "=========================================="
    echo "All tests completed."
    echo ""
    echo "Next Steps:"
    echo "1. Review test results above"
    echo "2. Check logs: kubectl logs -n korenet -l app=korenet-api"
    echo "3. Monitor compliance metrics in Grafana"
    echo "=========================================="
}

main() {
    test_health_check
    test_compliance_status
    test_create_vault
    test_aml_kyc
    test_ofac_screening
    display_summary
}

main "$@"
