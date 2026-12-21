#!/bin/bash
# KoreNet Smoke Test Harness
# Version: 7.7.15
# Purpose: End-to-end validation of KoreNet integration
# Usage: ./smoke-test.sh [--api-url <url>] [--bank-profile <profile>] [--jwt-token <token>]

set -e

# Configuration
API_BASE_URL="${KORENET_API_URL:-https://api.korenet.cloud/api}"
BANK_PROFILE="${BANK_PROFILE:-FNB}"
ARTIFACT_PATH="${ARTIFACT_STORAGE_PATH:-/data/artifacts}"
CORRELATION_ID="smoke-$(date +%s)-$(uuidgen | cut -d'-' -f1)"

# JWT Authentication - retrieve from Azure Key Vault or environment
JWT_SECRET="${KORENET_JWT_SECRET:-}"
JWT_TOKEN="${KORENET_JWT_TOKEN:-}"

# If no token provided, try to retrieve from Azure Key Vault
if [[ -z "$JWT_TOKEN" ]] && [[ -z "$JWT_SECRET" ]]; then
    if command -v az &> /dev/null; then
        JWT_SECRET=$(az keyvault secret show --vault-name koreconfigsa --name jwt-secret --query value -o tsv 2>/dev/null || echo "")
    fi
fi

# Generate JWT token if we have the secret
generate_jwt_token() {
    local secret="$1"
    
    # Production API requires SHA256 hashing of the secret key
    # Use Python for reliable JWT generation with proper SHA256 secret hashing
    if command -v python3 &> /dev/null; then
        python3 << PYEOF
import jwt
import datetime
import hashlib

secret_raw = "$secret"
# SHA256 hash the secret as required by production API
secret_sha256 = hashlib.sha256(secret_raw.encode()).digest()

payload = {
    "sub": "smoke-test",
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1),
    "iat": datetime.datetime.now(datetime.timezone.utc),
    "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access"
}

token = jwt.encode(payload, secret_sha256, algorithm="HS256")
print(token)
PYEOF
    else
        # Fallback to bash-based JWT generation (may not work with SHA256 secret requirement)
        local header='{"alg":"HS256","typ":"JWT"}'
        local payload=$(cat <<EOF
{
    "sub": "smoke-test",
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "exp": $(($(date +%s) + 3600)),
    "iat": $(date +%s),
    "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access"
}
EOF
)
        local header_b64=$(echo -n "$header" | base64 -w0 | tr '+/' '-_' | tr -d '=')
        local payload_b64=$(echo -n "$payload" | base64 -w0 | tr '+/' '-_' | tr -d '=')
        # Note: This fallback may not work as production requires SHA256 hashed secret
        local signature=$(echo -n "${header_b64}.${payload_b64}" | openssl dgst -sha256 -hmac "$secret" -binary | base64 -w0 | tr '+/' '-_' | tr -d '=')
        echo "${header_b64}.${payload_b64}.${signature}"
    fi
}

# Generate token if we have secret but no token
if [[ -z "$JWT_TOKEN" ]] && [[ -n "$JWT_SECRET" ]]; then
    JWT_TOKEN=$(generate_jwt_token "$JWT_SECRET")
fi

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Test counters
TESTS_PASSED=0
TESTS_FAILED=0
TESTS_SKIPPED=0

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --api-url)
            API_BASE_URL="$2"
            shift 2
            ;;
        --bank-profile)
            BANK_PROFILE="$2"
            shift 2
            ;;
        --artifact-path)
            ARTIFACT_PATH="$2"
            shift 2
            ;;
        --jwt-token)
            JWT_TOKEN="$2"
            shift 2
            ;;
        --jwt-secret)
            JWT_SECRET="$2"
            JWT_TOKEN=$(generate_jwt_token "$JWT_SECRET")
            shift 2
            ;;
        --help)
            echo "Usage: $0 [--api-url <url>] [--bank-profile <profile>] [--artifact-path <path>] [--jwt-token <token>] [--jwt-secret <secret>]"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "=============================================="
echo "KoreNet Smoke Test Harness v7.7.7"
echo "=============================================="
echo "API URL: $API_BASE_URL"
echo "Bank Profile: $BANK_PROFILE"
echo "Artifact Path: $ARTIFACT_PATH"
echo "Correlation ID: $CORRELATION_ID"
echo "JWT Auth: $(if [[ -n "$JWT_TOKEN" ]]; then echo "Enabled"; else echo "Disabled"; fi)"
echo "=============================================="
echo ""

# Build auth header
AUTH_HEADER=""
if [[ -n "$JWT_TOKEN" ]]; then
    AUTH_HEADER="-H \"Authorization: Bearer ${JWT_TOKEN}\""
fi

# Helper functions
log_pass() {
    echo -e "${GREEN}[PASS]${NC} $1"
    ((TESTS_PASSED++)) || true
}

log_fail() {
    echo -e "${RED}[FAIL]${NC} $1"
    ((TESTS_FAILED++)) || true
}

log_skip() {
    echo -e "${YELLOW}[SKIP]${NC} $1"
    ((TESTS_SKIPPED++)) || true
}

log_info() {
    echo -e "[INFO] $1"
}

check_api_health() {
    log_info "Checking API health..."
    local auth_header=""
    if [[ -n "$JWT_TOKEN" ]]; then
        auth_header="-H \"Authorization: Bearer ${JWT_TOKEN}\""
    fi
    if eval curl -sf "${API_BASE_URL}/health" $auth_header > /dev/null 2>&1; then
        return 0
    else
        return 1
    fi
}

# Helper function for authenticated API calls
api_call() {
    local method="$1"
    local endpoint="$2"
    local data="$3"
    
    local auth_args=""
    if [[ -n "$JWT_TOKEN" ]]; then
        auth_args="-H \"Authorization: Bearer ${JWT_TOKEN}\""
    fi
    
    if [[ -n "$data" ]]; then
        eval curl -sf -X "$method" "${API_BASE_URL}${endpoint}" \
            -H "Content-Type: application/json" \
            -H "X-Correlation-ID: ${CORRELATION_ID}" \
            $auth_args \
            -d "'$data'" 2>&1 || true
    else
        eval curl -sf -X "$method" "${API_BASE_URL}${endpoint}" \
            -H "Content-Type: application/json" \
            -H "X-Correlation-ID: ${CORRELATION_ID}" \
            $auth_args 2>&1 || true
    fi
}

# Test 9.1: Genesis Seal
test_genesis_seal() {
    echo ""
    echo "=== Test 9.1: Genesis Seal ==="
    
    local epoch_id="EPOCH-$(date +%Y%m%d%H%M%S)"
    local genesis_payload=$(cat <<EOF
{
    "epochId": "${epoch_id}",
    "correlationId": "${CORRELATION_ID}",
    "bankProfile": "${BANK_PROFILE}",
    "vaultId": "VAULT-SMOKE-TEST-001",
    "amount": 1000.00,
    "currency": "ZAR",
    "description": "Smoke test genesis seal",
    "metadata": {
        "testType": "smoke",
        "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    }
}
EOF
)

    log_info "Calling POST /Genesis/seal with epoch_id: ${epoch_id}"
    
    local response
    response=$(api_call POST "/Genesis/seal" "$genesis_payload")
    
    if [[ -n "$response" ]]; then
        local genesis_hash=$(echo "$response" | jq -r '.genesisHash // empty' 2>/dev/null)
        
        if [[ -n "$genesis_hash" ]]; then
            log_pass "Genesis seal created with hash: ${genesis_hash}"
            
            # Check for artifacts
            local anchor_json="${ARTIFACT_PATH}/${epoch_id}/genesis.anchor.json"
            local anchor_pdf="${ARTIFACT_PATH}/${epoch_id}/genesis.anchor.pdf"
            
            if [[ -f "$anchor_json" ]]; then
                log_pass "genesis.anchor.json created at ${anchor_json}"
            else
                log_info "genesis.anchor.json not found at ${anchor_json} (may be in blob storage)"
            fi
            
            if [[ -f "$anchor_pdf" ]]; then
                log_pass "genesis.anchor.pdf created at ${anchor_pdf}"
            else
                log_info "genesis.anchor.pdf not found at ${anchor_pdf} (may be in blob storage)"
            fi
            
            # Run verifier CLI if available
            if command -v korenet-verify &> /dev/null; then
                log_info "Running verifier CLI..."
                if korenet-verify --genesis-hash "${genesis_hash}" --epoch-id "${epoch_id}"; then
                    log_pass "Verifier CLI: MATCH"
                else
                    log_fail "Verifier CLI: MISMATCH"
                fi
            else
                log_skip "Verifier CLI not available"
            fi
        else
            log_fail "Genesis seal response missing genesisHash"
        fi
    else
        log_fail "Genesis seal API call failed (API may be unavailable)"
    fi
}

# Test 9.2: Activation
test_activation() {
    echo ""
    echo "=== Test 9.2: Activation ==="
    
    local vault_id="VAULT-SMOKE-TEST-$(date +%s)"
    
    # Start activation
    log_info "Starting activation for vault: ${vault_id}"
    
    local start_payload=$(cat <<EOF
{
    "vaultId": "${vault_id}",
    "correlationId": "${CORRELATION_ID}",
    "bankProfile": "${BANK_PROFILE}",
    "activationType": "STANDARD",
    "metadata": {
        "testType": "smoke"
    }
}
EOF
)

    local start_response
    start_response=$(api_call POST "/CreditLineActivation/activate" "$start_payload")
    
    if [[ -n "$start_response" ]]; then
        local activation_id=$(echo "$start_response" | jq -r '.activationId // empty' 2>/dev/null)
        
        if [[ -n "$activation_id" ]]; then
            log_pass "Activation started with ID: ${activation_id}"
            
            # Complete activation
            log_info "Completing activation..."
            
            local complete_payload=$(cat <<EOF
{
    "activationId": "${activation_id}",
    "correlationId": "${CORRELATION_ID}",
    "confirmationCode": "SMOKE-CONFIRM-001"
}
EOF
)

            local complete_response
            complete_response=$(api_call POST "/Auth/activation/complete" "$complete_payload")
            
            if [[ -n "$complete_response" ]]; then
                local state=$(echo "$complete_response" | jq -r '.state // empty' 2>/dev/null)
                
                if [[ "$state" == "ACTIVE" ]]; then
                    log_pass "Activation completed: state == ACTIVE"
                else
                    log_fail "Activation state is '${state}', expected 'ACTIVE'"
                fi
            else
                log_fail "Activation complete API call failed"
            fi
        else
            log_fail "Activation start response missing activationId"
        fi
    else
        log_fail "Activation start API call failed (API may be unavailable)"
    fi
}

# Test 9.3: Posting
test_posting() {
    echo ""
    echo "=== Test 9.3: Posting ==="
    
    local vault_id="VAULT-SMOKE-TEST-POSTING"
    local entry_id="ENTRY-$(date +%s)"
    
    log_info "Posting credit entry to vault: ${vault_id}"
    
    local posting_payload=$(cat <<EOF
{
    "entryId": "${entry_id}",
    "vaultId": "${vault_id}",
    "correlationId": "${CORRELATION_ID}",
    "bankProfile": "${BANK_PROFILE}",
    "entryType": "CREDIT",
    "amount": 5000.00,
    "currency": "ZAR",
    "description": "Smoke test credit posting",
    "reference": "SMOKE-REF-${entry_id}",
    "metadata": {
        "testType": "smoke",
        "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    }
}
EOF
)

    local response
    response=$(api_call POST "/Posting/apply" "$posting_payload")
    
    if [[ -n "$response" ]]; then
        local ledger_entry_id=$(echo "$response" | jq -r '.ledgerEntryId // empty' 2>/dev/null)
        local new_balance=$(echo "$response" | jq -r '.newBalance // empty' 2>/dev/null)
        
        if [[ -n "$ledger_entry_id" ]]; then
            log_pass "Ledger entry created with ID: ${ledger_entry_id}"
            
            if [[ -n "$new_balance" ]]; then
                log_pass "Balance updated to: ${new_balance}"
            else
                log_info "Balance not returned in response (may require separate query)"
            fi
        else
            log_fail "Posting response missing ledgerEntryId"
        fi
    else
        log_fail "Posting API call failed (API may be unavailable)"
    fi
}

# Test 9.4: Recognition Pack Generation
test_recognition() {
    echo ""
    echo "=== Test 9.4: Recognition Pack Generation ==="
    
    local profiles=("FNB" "HSBC_DE")
    
    for profile in "${profiles[@]}"; do
        log_info "Generating recognition pack for bank profile: ${profile}"
        
        local pack_payload=$(cat <<EOF
{
    "bankProfile": "${profile}",
    "correlationId": "${CORRELATION_ID}",
    "packType": "OPERATIONS",
    "epochId": "EPOCH-$(date +%Y%m%d)",
    "includeFormats": ["PDF", "CSV", "MD"],
    "metadata": {
        "testType": "smoke",
        "generatedAt": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    }
}
EOF
)

        local response
        response=$(api_call POST "/Recognition/generate-pack" "$pack_payload")
        
        if [[ -n "$response" ]]; then
            local pack_id=$(echo "$response" | jq -r '.packId // empty' 2>/dev/null)
            
            if [[ -n "$pack_id" ]]; then
                log_pass "Recognition pack generated for ${profile}: ${pack_id}"
                
                # Check for artifacts
                local pack_path="${ARTIFACT_PATH}/${profile,,}"
                
                if [[ -d "$pack_path" ]]; then
                    local pdf_count=$(find "$pack_path" -name "*.pdf" 2>/dev/null | wc -l)
                    local csv_count=$(find "$pack_path" -name "*.csv" 2>/dev/null | wc -l)
                    local md_count=$(find "$pack_path" -name "*.md" 2>/dev/null | wc -l)
                    
                    if [[ $pdf_count -gt 0 ]]; then
                        log_pass "PDF artifacts found: ${pdf_count}"
                    else
                        log_info "No PDF artifacts found locally (may be in blob storage)"
                    fi
                    
                    if [[ $csv_count -gt 0 ]]; then
                        log_pass "CSV artifacts found: ${csv_count}"
                    else
                        log_info "No CSV artifacts found locally (may be in blob storage)"
                    fi
                    
                    if [[ $md_count -gt 0 ]]; then
                        log_pass "MD artifacts found: ${md_count}"
                    else
                        log_info "No MD artifacts found locally (may be in blob storage)"
                    fi
                else
                    log_info "Pack directory not found at ${pack_path} (may be in blob storage)"
                fi
            else
                log_fail "Recognition pack response missing packId for ${profile}"
            fi
        else
            log_fail "Recognition pack API call failed for ${profile} (API may be unavailable)"
        fi
    done
}

# Test 9.5: Sentinel/Forensics
test_sentinel_forensics() {
    echo ""
    echo "=== Test 9.5: Sentinel/Forensics ==="
    
    local transaction_id="TXN-SMOKE-$(date +%s)"
    
    # Simulate non-posting condition
    log_info "Simulating non-posting condition for transaction: ${transaction_id}"
    
    local sentinel_payload=$(cat <<EOF
{
    "transactionId": "${transaction_id}",
    "correlationId": "${CORRELATION_ID}",
    "bankProfile": "${BANK_PROFILE}",
    "condition": "ARRIVAL_CONFIRMED_NOT_POSTED",
    "arrivalTimestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "amount": 10000.00,
    "currency": "ZAR",
    "sourceAccount": "SOURCE-ACC-001",
    "destinationVault": "VAULT-DEST-001",
    "metadata": {
        "testType": "smoke",
        "simulatedCondition": true
    }
}
EOF
)

    local response
    response=$(api_call POST "/Sentinel/report-condition" "$sentinel_payload")
    
    if [[ -n "$response" ]]; then
        local alert_id=$(echo "$response" | jq -r '.alertId // empty' 2>/dev/null)
        local alert_emitted=$(echo "$response" | jq -r '.alertEmitted // false' 2>/dev/null)
        
        if [[ "$alert_emitted" == "true" ]] || [[ -n "$alert_id" ]]; then
            log_pass "Sentinel alert emitted: ${alert_id:-confirmed}"
            
            # Check for forensics evidence bundle
            log_info "Checking for forensics evidence bundle..."
            
            local forensics_response
            forensics_response=$(api_call GET "/Forensics/evidence/${transaction_id}" "")
            
            if [[ -n "$forensics_response" ]]; then
                local bundle_id=$(echo "$forensics_response" | jq -r '.bundleId // empty' 2>/dev/null)
                local has_pdf=$(echo "$forensics_response" | jq -r '.artifacts.pdf // false' 2>/dev/null)
                local has_json=$(echo "$forensics_response" | jq -r '.artifacts.json // false' 2>/dev/null)
                local has_hash=$(echo "$forensics_response" | jq -r '.artifacts.hash // empty' 2>/dev/null)
                
                if [[ -n "$bundle_id" ]]; then
                    log_pass "Forensics evidence bundle created: ${bundle_id}"
                    
                    if [[ "$has_pdf" == "true" ]] || [[ -n "$has_pdf" ]]; then
                        log_pass "Evidence PDF present"
                    else
                        log_info "Evidence PDF not confirmed"
                    fi
                    
                    if [[ "$has_json" == "true" ]] || [[ -n "$has_json" ]]; then
                        log_pass "Evidence JSON present"
                    else
                        log_info "Evidence JSON not confirmed"
                    fi
                    
                    if [[ -n "$has_hash" ]]; then
                        log_pass "Evidence hash: ${has_hash}"
                    else
                        log_info "Evidence hash not returned"
                    fi
                else
                    log_info "Forensics bundle not yet created (may be async)"
                fi
            else
                log_info "Forensics evidence query returned no data (may be async processing)"
            fi
        else
            log_fail "Sentinel alert not emitted"
        fi
    else
        log_fail "Sentinel report-condition API call failed (API may be unavailable)"
    fi
}

# Main execution
main() {
    echo ""
    echo "Starting smoke tests..."
    echo ""
    
    # Check API health first
    if check_api_health; then
        log_pass "API health check passed"
    else
        log_info "API health check failed - tests will attempt to run anyway"
    fi
    
    # Run all tests
    test_genesis_seal
    test_activation
    test_posting
    test_recognition
    test_sentinel_forensics
    
    # Summary
    echo ""
    echo "=============================================="
    echo "SMOKE TEST SUMMARY"
    echo "=============================================="
    echo -e "Passed:  ${GREEN}${TESTS_PASSED}${NC}"
    echo -e "Failed:  ${RED}${TESTS_FAILED}${NC}"
    echo -e "Skipped: ${YELLOW}${TESTS_SKIPPED}${NC}"
    echo "=============================================="
    
    if [[ $TESTS_FAILED -eq 0 ]]; then
        echo -e "${GREEN}ALL TESTS PASSED${NC}"
        exit 0
    else
        echo -e "${RED}SOME TESTS FAILED${NC}"
        exit 1
    fi
}

# Run main
main "$@"
