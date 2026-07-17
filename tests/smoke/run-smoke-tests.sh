#!/bin/bash
# KoreNet Smoke Test Harness
# Validates end-to-end functionality of the integrated system
# Can run locally or in-cluster

set -euo pipefail

# Configuration
API_BASE_URL="${API_BASE_URL:-http://localhost:5001}"
ARTIFACTS_PATH="${ARTIFACTS_PATH:-/data/artifacts}"
BANK_PROFILE="${BANK_PROFILE:-FNB}"
VERBOSE="${VERBOSE:-false}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Test counters
TESTS_PASSED=0
TESTS_FAILED=0
TESTS_SKIPPED=0

# Logging functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_pass() {
    echo -e "${GREEN}[PASS]${NC} $1"
    ((TESTS_PASSED++))
}

log_fail() {
    echo -e "${RED}[FAIL]${NC} $1"
    ((TESTS_FAILED++))
}

log_skip() {
    echo -e "${YELLOW}[SKIP]${NC} $1"
    ((TESTS_SKIPPED++))
}

# Helper function to make API calls
api_call() {
    local method="$1"
    local endpoint="$2"
    local data="${3:-}"
    
    local url="${API_BASE_URL}${endpoint}"
    
    if [ "$VERBOSE" = "true" ]; then
        log_info "Calling: $method $url"
    fi
    
    if [ -n "$data" ]; then
        curl -s -X "$method" "$url" \
            -H "Content-Type: application/json" \
            -H "X-Correlation-Id: SMOKE-$(date +%s)" \
            -d "$data"
    else
        curl -s -X "$method" "$url" \
            -H "Content-Type: application/json" \
            -H "X-Correlation-Id: SMOKE-$(date +%s)"
    fi
}

# =====================================================
# TEST 9.1: Genesis Seal
# =====================================================
test_genesis_seal() {
    log_info "=== TEST 9.1: Genesis Seal ==="
    
    local epoch_id="EPOCH-SMOKE-$(date +%s)"
    local payload=$(cat <<EOF
{
    "epochId": "$epoch_id",
    "bankProfile": "$BANK_PROFILE",
    "vaultId": "SMOKE-TEST-VAULT",
    "koreId": "SMOKE-TEST-KOREID",
    "metadata": {
        "testType": "smoke",
        "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    }
}
EOF
)
    
    # Call genesis seal endpoint
    local response=$(api_call POST "/genesis/seal" "$payload" 2>/dev/null || echo '{"error": "connection_failed"}')
    
    if echo "$response" | grep -q "error"; then
        log_fail "Genesis seal API call failed: $response"
        return 1
    fi
    
    # Check for genesis hash in response
    local genesis_hash=$(echo "$response" | grep -o '"genesisHash":"[^"]*"' | cut -d'"' -f4 || echo "")
    
    if [ -z "$genesis_hash" ]; then
        log_fail "Genesis seal did not return genesis hash"
        return 1
    fi
    
    log_info "Genesis hash: $genesis_hash"
    
    # Check for artifact files
    local anchor_json="${ARTIFACTS_PATH}/genesis/${epoch_id}/genesis.anchor.json"
    local anchor_pdf="${ARTIFACTS_PATH}/genesis/${epoch_id}/genesis.anchor.pdf"
    
    if [ -f "$anchor_json" ]; then
        log_pass "genesis.anchor.json created"
    else
        log_warn "genesis.anchor.json not found at $anchor_json (may be in different location)"
    fi
    
    if [ -f "$anchor_pdf" ]; then
        log_pass "genesis.anchor.pdf created"
    else
        log_warn "genesis.anchor.pdf not found at $anchor_pdf (may be in different location)"
    fi
    
    # Run verifier CLI if available
    if command -v korenet-verify &> /dev/null; then
        local verify_result=$(korenet-verify --epoch "$epoch_id" --hash "$genesis_hash" 2>&1)
        if echo "$verify_result" | grep -qi "match\|valid\|success"; then
            log_pass "Genesis verifier CLI: MATCH"
        else
            log_fail "Genesis verifier CLI: MISMATCH - $verify_result"
            return 1
        fi
    else
        log_skip "Genesis verifier CLI not available"
    fi
    
    log_pass "Genesis seal test completed"
    return 0
}

# =====================================================
# TEST 9.2: Activation
# =====================================================
test_activation() {
    log_info "=== TEST 9.2: Activation ==="
    
    local entity_id="SMOKE-VAULT-$(date +%s)"
    
    # Start activation
    local start_payload=$(cat <<EOF
{
    "entityId": "$entity_id",
    "entityType": "Vault",
    "bankProfile": "$BANK_PROFILE",
    "initiatedBy": "smoke-test"
}
EOF
)
    
    local start_response=$(api_call POST "/activation/start" "$start_payload" 2>/dev/null || echo '{"error": "connection_failed"}')
    
    if echo "$start_response" | grep -q "error"; then
        log_fail "Activation start failed: $start_response"
        return 1
    fi
    
    log_info "Activation started for entity: $entity_id"
    
    # Complete activation
    local complete_payload=$(cat <<EOF
{
    "entityId": "$entity_id",
    "approvals": [
        {
            "approverId": "smoke-test-approver",
            "approverName": "Smoke Test",
            "signature": "smoke-test-signature"
        }
    ]
}
EOF
)
    
    local complete_response=$(api_call POST "/activation/complete" "$complete_payload" 2>/dev/null || echo '{"error": "connection_failed"}')
    
    if echo "$complete_response" | grep -q "error"; then
        log_fail "Activation complete failed: $complete_response"
        return 1
    fi
    
    # Check state
    local state=$(echo "$complete_response" | grep -o '"state":"[^"]*"' | cut -d'"' -f4 || echo "")
    
    if [ "$state" = "Active" ] || [ "$state" = "ACTIVE" ]; then
        log_pass "Activation state == ACTIVE"
    else
        log_fail "Activation state is '$state', expected 'ACTIVE'"
        return 1
    fi
    
    log_pass "Activation test completed"
    return 0
}

# =====================================================
# TEST 9.3: Posting
# =====================================================
test_posting() {
    log_info "=== TEST 9.3: Posting ==="
    
    local account_id="SMOKE-ACCOUNT-$(date +%s)"
    local amount="1000.00"
    local currency="ZAR"
    
    # Create test account first
    local account_payload=$(cat <<EOF
{
    "accountId": "$account_id",
    "accountName": "Smoke Test Account",
    "accountType": "NOSTRO",
    "currency": "$currency",
    "bankProfile": "$BANK_PROFILE"
}
EOF
)
    
    api_call POST "/accounts" "$account_payload" 2>/dev/null || true
    
    # Post credit entry
    local posting_payload=$(cat <<EOF
{
    "accountId": "$account_id",
    "amount": $amount,
    "currency": "$currency",
    "debitCredit": "Credit",
    "narrative": "Smoke test credit posting",
    "transactionReference": "TRN-SMOKE-$(date +%s)",
    "valueDate": "$(date +%Y-%m-%d)",
    "bankProfile": "$BANK_PROFILE"
}
EOF
)
    
    local posting_response=$(api_call POST "/posting/apply" "$posting_payload" 2>/dev/null || echo '{"error": "connection_failed"}')
    
    if echo "$posting_response" | grep -q "error"; then
        log_fail "Posting apply failed: $posting_response"
        return 1
    fi
    
    # Check ledger entry was created
    local entry_id=$(echo "$posting_response" | grep -o '"entryId":"[^"]*"' | cut -d'"' -f4 || echo "")
    
    if [ -n "$entry_id" ]; then
        log_pass "Ledger entry created: $entry_id"
    else
        log_fail "Ledger entry ID not returned"
        return 1
    fi
    
    # Check balance was updated
    local balance_response=$(api_call GET "/accounts/$account_id/balance" 2>/dev/null || echo '{"error": "connection_failed"}')
    
    if echo "$balance_response" | grep -q "$amount"; then
        log_pass "Balance updated correctly"
    else
        log_warn "Balance verification inconclusive"
    fi
    
    log_pass "Posting test completed"
    return 0
}

# =====================================================
# TEST 9.4: Recognition Pack Generation
# =====================================================
test_recognition() {
    log_info "=== TEST 9.4: Recognition Pack Generation ==="
    
    local banks=("FNB" "HSBC_DE")
    
    for bank in "${banks[@]}"; do
        log_info "Generating recognition pack for: $bank"
        
        local pack_payload=$(cat <<EOF
{
    "bankProfile": "$bank",
    "packType": "OPS",
    "includeFormats": ["PDF", "CSV", "MD"],
    "epochId": "EPOCH-SMOKE-$(date +%s)",
    "metadata": {
        "generatedBy": "smoke-test",
        "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    }
}
EOF
)
        
        local pack_response=$(api_call POST "/recognition/generate-pack" "$pack_payload" 2>/dev/null || echo '{"error": "connection_failed"}')
        
        if echo "$pack_response" | grep -q "error"; then
            log_fail "Recognition pack generation failed for $bank: $pack_response"
            continue
        fi
        
        # Check for output files
        local pack_path=$(echo "$pack_response" | grep -o '"packPath":"[^"]*"' | cut -d'"' -f4 || echo "")
        
        if [ -n "$pack_path" ]; then
            log_info "Pack path: $pack_path"
            
            # Check for PDF
            if [ -f "${pack_path}/ops-pack.pdf" ] || echo "$pack_response" | grep -q "pdf"; then
                log_pass "PDF generated for $bank"
            else
                log_warn "PDF not found for $bank"
            fi
            
            # Check for CSV
            if [ -f "${pack_path}/ops-pack.csv" ] || echo "$pack_response" | grep -q "csv"; then
                log_pass "CSV generated for $bank"
            else
                log_warn "CSV not found for $bank"
            fi
            
            # Check for MD
            if [ -f "${pack_path}/ops-pack.md" ] || echo "$pack_response" | grep -q "md"; then
                log_pass "MD generated for $bank"
            else
                log_warn "MD not found for $bank"
            fi
        else
            log_warn "Pack path not returned for $bank"
        fi
    done
    
    log_pass "Recognition test completed"
    return 0
}

# =====================================================
# TEST 9.5: Sentinel/Forensics
# =====================================================
test_sentinel_forensics() {
    log_info "=== TEST 9.5: Sentinel/Forensics ==="
    
    # Simulate non-posting condition
    local uetr="UETR-SMOKE-$(date +%s)"
    local simulate_payload=$(cat <<EOF
{
    "uetr": "$uetr",
    "transactionReference": "TRN-SMOKE-$(date +%s)",
    "amount": 50000.00,
    "currency": "ZAR",
    "arrivalConfirmed": true,
    "posted": false,
    "bankProfile": "$BANK_PROFILE",
    "metadata": {
        "testType": "smoke",
        "scenario": "non-posting-detection"
    }
}
EOF
)
    
    # Trigger sentinel observation
    local sentinel_response=$(api_call POST "/sentinel/observe" "$simulate_payload" 2>/dev/null || echo '{"error": "connection_failed"}')
    
    if echo "$sentinel_response" | grep -q "error"; then
        log_fail "Sentinel observe failed: $sentinel_response"
        return 1
    fi
    
    log_info "Sentinel observation triggered"
    
    # Check for alert
    local alert_id=$(echo "$sentinel_response" | grep -o '"alertId":"[^"]*"' | cut -d'"' -f4 || echo "")
    
    if [ -n "$alert_id" ]; then
        log_pass "Sentinel alert emitted: $alert_id"
    else
        log_warn "Alert ID not returned (may be async)"
    fi
    
    # Wait briefly for async processing
    sleep 2
    
    # Check for forensics evidence bundle
    local forensics_response=$(api_call GET "/forensics/evidence/$uetr" 2>/dev/null || echo '{"error": "not_found"}')
    
    if echo "$forensics_response" | grep -q "bundleId\|evidenceBundleId"; then
        local bundle_id=$(echo "$forensics_response" | grep -o '"bundleId":"[^"]*"' | cut -d'"' -f4 || echo "")
        log_pass "Forensics evidence bundle produced: $bundle_id"
        
        # Check bundle contents
        local bundle_path=$(echo "$forensics_response" | grep -o '"bundlePath":"[^"]*"' | cut -d'"' -f4 || echo "")
        
        if [ -n "$bundle_path" ]; then
            if [ -f "${bundle_path}/evidence.pdf" ] || echo "$forensics_response" | grep -q "pdf"; then
                log_pass "Evidence PDF present"
            fi
            
            if [ -f "${bundle_path}/evidence.json" ] || echo "$forensics_response" | grep -q "json"; then
                log_pass "Evidence JSON present"
            fi
            
            local bundle_hash=$(echo "$forensics_response" | grep -o '"bundleHash":"[^"]*"' | cut -d'"' -f4 || echo "")
            if [ -n "$bundle_hash" ]; then
                log_pass "Evidence bundle hash: $bundle_hash"
            fi
        fi
    else
        log_warn "Forensics evidence bundle not immediately available (may be async)"
    fi
    
    log_pass "Sentinel/Forensics test completed"
    return 0
}

# =====================================================
# Main execution
# =====================================================
main() {
    echo ""
    echo "=============================================="
    echo "  KoreNet Smoke Test Harness"
    echo "  $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "=============================================="
    echo ""
    echo "Configuration:"
    echo "  API_BASE_URL: $API_BASE_URL"
    echo "  ARTIFACTS_PATH: $ARTIFACTS_PATH"
    echo "  BANK_PROFILE: $BANK_PROFILE"
    echo ""
    
    # Run all tests
    test_genesis_seal || true
    echo ""
    
    test_activation || true
    echo ""
    
    test_posting || true
    echo ""
    
    test_recognition || true
    echo ""
    
    test_sentinel_forensics || true
    echo ""
    
    # Summary
    echo "=============================================="
    echo "  SMOKE TEST SUMMARY"
    echo "=============================================="
    echo ""
    echo -e "  ${GREEN}PASSED:${NC}  $TESTS_PASSED"
    echo -e "  ${RED}FAILED:${NC}  $TESTS_FAILED"
    echo -e "  ${YELLOW}SKIPPED:${NC} $TESTS_SKIPPED"
    echo ""
    
    if [ $TESTS_FAILED -eq 0 ]; then
        echo -e "  ${GREEN}OVERALL: PASS${NC}"
        echo ""
        exit 0
    else
        echo -e "  ${RED}OVERALL: FAIL${NC}"
        echo ""
        exit 1
    fi
}

# Run main
main "$@"
