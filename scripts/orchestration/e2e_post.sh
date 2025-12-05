#!/bin/bash
# =============================================================================
# KoreNet End-to-End Post Orchestration Script
# Version: 7.7.7
# Description: Performs the three-step convert -> audit -> post API sequence
# =============================================================================

set -euo pipefail

# Configuration
KORE_ORCH_URL="${KORE_ORCH_URL:-https://kore-orch.korenet.cloud}"
OP_JWT="${OP_JWT:-}"
VALUATION_UUID="${1:-}"
COMPLIANCE_PROFILE="${2:-default}"
FLOWS="${3:-GLOBAL>LOCAL,LOCAL>GLOBAL,MIRROR}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Usage
usage() {
    cat << EOF
Usage: $0 <VALUATION_UUID> [COMPLIANCE_PROFILE] [FLOWS]

Arguments:
  VALUATION_UUID      UUID of the Beijing valuation anchor (required)
  COMPLIANCE_PROFILE  Compliance profile to use (default: default)
                      Options: default, high_value, sovereign
  FLOWS               Comma-separated list of flows (default: GLOBAL>LOCAL,LOCAL>GLOBAL,MIRROR)

Environment Variables:
  KORE_ORCH_URL       KoreOrch service URL (default: https://kore-orch.korenet.cloud)
  OP_JWT              Operator JWT token (required)

Examples:
  $0 550e8400-e29b-41d4-a716-446655440000
  $0 550e8400-e29b-41d4-a716-446655440000 high_value
  $0 550e8400-e29b-41d4-a716-446655440000 sovereign "GLOBAL>LOCAL,LOCAL>GLOBAL,MIRROR"

EOF
    exit 1
}

# Validate inputs
validate_inputs() {
    if [[ -z "$VALUATION_UUID" ]]; then
        log_error "VALUATION_UUID is required"
        usage
    fi

    if [[ -z "$OP_JWT" ]]; then
        log_error "OP_JWT environment variable is required"
        exit 1
    fi

    # Validate UUID format
    if ! [[ "$VALUATION_UUID" =~ ^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$ ]]; then
        log_error "Invalid VALUATION_UUID format. Expected UUID format."
        exit 1
    fi
}

# Step 1: Convert valuation to liquidity token
convert_valuation() {
    log_info "Step 1: Converting valuation to liquidity token..."
    
    local response
    response=$(curl -s -w "\n%{http_code}" -X POST "${KORE_ORCH_URL}/api/v1/convert" \
        -H "Authorization: Bearer ${OP_JWT}" \
        -H "Content-Type: application/json" \
        -d "{
            \"valuation_id\": \"${VALUATION_UUID}\",
            \"requested_by\": \"ops@korenet.cloud\"
        }")
    
    local http_code
    http_code=$(echo "$response" | tail -n1)
    local body
    body=$(echo "$response" | sed '$d')
    
    if [[ "$http_code" -ne 200 && "$http_code" -ne 201 ]]; then
        log_error "Failed to convert valuation. HTTP $http_code"
        echo "$body" | jq . 2>/dev/null || echo "$body"
        exit 1
    fi
    
    LIQUIDITY_TOKEN=$(echo "$body" | jq -r '.liquidity_token')
    TOKEN_STATUS=$(echo "$body" | jq -r '.status')
    
    if [[ "$LIQUIDITY_TOKEN" == "null" || -z "$LIQUIDITY_TOKEN" ]]; then
        log_error "Failed to extract liquidity token from response"
        echo "$body" | jq .
        exit 1
    fi
    
    log_success "Liquidity token created: $LIQUIDITY_TOKEN (status: $TOKEN_STATUS)"
    echo "$body" | jq .
}

# Step 2: Request audit stamp
request_audit() {
    log_info "Step 2: Requesting audit stamp..."
    
    local response
    response=$(curl -s -w "\n%{http_code}" -X POST "${KORE_ORCH_URL}/api/v1/audit" \
        -H "Authorization: Bearer ${OP_JWT}" \
        -H "Content-Type: application/json" \
        -d "{
            \"token\": \"${LIQUIDITY_TOKEN}\",
            \"compliance_profile\": \"${COMPLIANCE_PROFILE}\",
            \"meta\": {
                \"origin\": \"Beijing\",
                \"valuation_id\": \"${VALUATION_UUID}\"
            }
        }")
    
    local http_code
    http_code=$(echo "$response" | tail -n1)
    local body
    body=$(echo "$response" | sed '$d')
    
    if [[ "$http_code" -ne 200 && "$http_code" -ne 201 ]]; then
        log_error "Failed to request audit stamp. HTTP $http_code"
        echo "$body" | jq . 2>/dev/null || echo "$body"
        exit 1
    fi
    
    AUDIT_ID=$(echo "$body" | jq -r '.audit_id')
    AUDIT_STATUS=$(echo "$body" | jq -r '.status')
    AUDIT_SIGNATURE=$(echo "$body" | jq -r '.signature')
    
    if [[ "$AUDIT_ID" == "null" || -z "$AUDIT_ID" ]]; then
        log_error "Failed to extract audit ID from response"
        echo "$body" | jq .
        exit 1
    fi
    
    if [[ "$AUDIT_STATUS" != "approved" ]]; then
        log_warn "Audit status is not 'approved': $AUDIT_STATUS"
    fi
    
    log_success "Audit stamp received: $AUDIT_ID (status: $AUDIT_STATUS)"
    echo "$body" | jq .
}

# Step 3: Trigger triple-flow post
trigger_post() {
    log_info "Step 3: Triggering triple-flow post..."
    
    # Convert comma-separated flows to JSON array
    local flows_json
    flows_json=$(echo "$FLOWS" | tr ',' '\n' | jq -R . | jq -s .)
    
    local response
    response=$(curl -s -w "\n%{http_code}" -X POST "${KORE_ORCH_URL}/api/v1/post" \
        -H "Authorization: Bearer ${OP_JWT}" \
        -H "Content-Type: application/json" \
        -d "{
            \"token\": \"${LIQUIDITY_TOKEN}\",
            \"audit_id\": \"${AUDIT_ID}\",
            \"audit_signature\": \"${AUDIT_SIGNATURE}\",
            \"flows\": ${flows_json},
            \"release\": \"NOW\",
            \"priority\": \"HIGH\"
        }")
    
    local http_code
    http_code=$(echo "$response" | tail -n1)
    local body
    body=$(echo "$response" | sed '$d')
    
    if [[ "$http_code" -ne 200 && "$http_code" -ne 201 && "$http_code" -ne 202 ]]; then
        log_error "Failed to trigger post. HTTP $http_code"
        echo "$body" | jq . 2>/dev/null || echo "$body"
        exit 1
    fi
    
    POST_ID=$(echo "$body" | jq -r '.post_id')
    POST_STATUS=$(echo "$body" | jq -r '.status')
    
    if [[ "$POST_ID" == "null" || -z "$POST_ID" ]]; then
        log_error "Failed to extract post ID from response"
        echo "$body" | jq .
        exit 1
    fi
    
    log_success "Post triggered: $POST_ID (status: $POST_STATUS)"
    echo "$body" | jq .
}

# Monitor post status
monitor_post() {
    log_info "Monitoring post status..."
    
    local max_attempts=30
    local attempt=0
    local wait_seconds=10
    
    while [[ $attempt -lt $max_attempts ]]; do
        local response
        response=$(curl -s -X GET "${KORE_ORCH_URL}/api/v1/post/${POST_ID}" \
            -H "Authorization: Bearer ${OP_JWT}")
        
        local status
        status=$(echo "$response" | jq -r '.status')
        
        case "$status" in
            "settled")
                log_success "Post settled successfully!"
                echo "$response" | jq .
                return 0
                ;;
            "failed"|"revoked")
                log_error "Post failed with status: $status"
                echo "$response" | jq .
                return 1
                ;;
            "broadcasting"|"accepted"|"pending")
                log_info "Post status: $status (attempt $((attempt+1))/$max_attempts)"
                ;;
            *)
                log_warn "Unknown status: $status"
                ;;
        esac
        
        ((attempt++))
        sleep $wait_seconds
    done
    
    log_warn "Monitoring timed out. Last status: $status"
    return 1
}

# Main execution
main() {
    echo "=============================================="
    echo "KoreNet E2E Post Orchestration"
    echo "Version: 7.7.7"
    echo "=============================================="
    echo ""
    
    validate_inputs
    
    log_info "Configuration:"
    log_info "  KORE_ORCH_URL: $KORE_ORCH_URL"
    log_info "  VALUATION_UUID: $VALUATION_UUID"
    log_info "  COMPLIANCE_PROFILE: $COMPLIANCE_PROFILE"
    log_info "  FLOWS: $FLOWS"
    echo ""
    
    # Execute the three-step flow
    convert_valuation
    echo ""
    
    request_audit
    echo ""
    
    trigger_post
    echo ""
    
    # Monitor until settled or timeout
    if monitor_post; then
        echo ""
        log_success "=============================================="
        log_success "E2E Post completed successfully!"
        log_success "  Liquidity Token: $LIQUIDITY_TOKEN"
        log_success "  Audit ID: $AUDIT_ID"
        log_success "  Post ID: $POST_ID"
        log_success "=============================================="
        exit 0
    else
        echo ""
        log_error "=============================================="
        log_error "E2E Post did not complete successfully"
        log_error "  Post ID: $POST_ID"
        log_error "  Consider running recursive-mirror if stalled"
        log_error "=============================================="
        exit 1
    fi
}

main "$@"
