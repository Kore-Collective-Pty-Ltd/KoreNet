#!/bin/bash
# =============================================================================
# KoreNet Force Post Now Script
# Version: 7.7.7
# Description: Immediate "force post now" command for known liquidity tokens
# =============================================================================

set -euo pipefail

# Configuration
KOREGLOBAL_URL="${KOREGLOBAL_URL:-https://koreglobal.korenet.cloud}"
POST_JWT="${POST_JWT:-}"
LIQUIDITY_TOKEN="${1:-}"
AUDIT_SIGNATURE="${2:-}"
FLOWS="${3:-GLOBAL>LOCAL,LOCAL>GLOBAL,MIRROR}"
PRIORITY="${4:-high}"
MIRROR_RETRY="${5:-5}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

usage() {
    cat << EOF
Usage: $0 <LIQUIDITY_TOKEN> <AUDIT_SIGNATURE> [FLOWS] [PRIORITY] [MIRROR_RETRY]

Arguments:
  LIQUIDITY_TOKEN   Liquidity token (e.g., LT-abcdef-12345) (required)
  AUDIT_SIGNATURE   Audit signature from koreaudit (required)
  FLOWS             Comma-separated flows (default: GLOBAL>LOCAL,LOCAL>GLOBAL,MIRROR)
  PRIORITY          Priority level: low, normal, high, critical (default: high)
  MIRROR_RETRY      Number of mirror retries (default: 5)

Environment Variables:
  KOREGLOBAL_URL    KoreGlobal service URL (default: https://koreglobal.korenet.cloud)
  POST_JWT          Post JWT token with broadcast authorization (required)

Examples:
  $0 LT-abcdef-12345 "<audit-signature>"
  $0 LT-abcdef-12345 "<audit-signature>" "GLOBAL>LOCAL,MIRROR" critical 10

EOF
    exit 1
}

validate_inputs() {
    if [[ -z "$LIQUIDITY_TOKEN" ]]; then
        log_error "LIQUIDITY_TOKEN is required"
        usage
    fi

    if [[ -z "$AUDIT_SIGNATURE" ]]; then
        log_error "AUDIT_SIGNATURE is required"
        usage
    fi

    if [[ -z "$POST_JWT" ]]; then
        log_error "POST_JWT environment variable is required"
        exit 1
    fi

    # Validate token format
    if ! [[ "$LIQUIDITY_TOKEN" =~ ^LT- ]]; then
        log_warn "Token does not start with 'LT-' prefix. Proceeding anyway."
    fi
}

force_broadcast() {
    log_info "Executing force broadcast..."
    
    # Convert comma-separated flows to JSON array
    local flows_json
    flows_json=$(echo "$FLOWS" | tr ',' '\n' | jq -R . | jq -s .)
    
    local response
    response=$(curl -s -w "\n%{http_code}" -X POST "${KOREGLOBAL_URL}/api/v1/broadcast" \
        -H "Authorization: Bearer ${POST_JWT}" \
        -H "Content-Type: application/json" \
        -d "{
            \"token\": \"${LIQUIDITY_TOKEN}\",
            \"audit_signature\": \"${AUDIT_SIGNATURE}\",
            \"flows\": ${flows_json},
            \"priority\": \"${PRIORITY}\",
            \"mirror_retry\": ${MIRROR_RETRY}
        }")
    
    local http_code
    http_code=$(echo "$response" | tail -n1)
    local body
    body=$(echo "$response" | sed '$d')
    
    if [[ "$http_code" -ne 200 && "$http_code" -ne 201 && "$http_code" -ne 202 ]]; then
        log_error "Force broadcast failed. HTTP $http_code"
        echo "$body" | jq . 2>/dev/null || echo "$body"
        exit 1
    fi
    
    local post_id
    post_id=$(echo "$body" | jq -r '.post_id')
    local status
    status=$(echo "$body" | jq -r '.status')
    
    log_success "Force broadcast accepted!"
    log_success "  Post ID: $post_id"
    log_success "  Status: $status"
    echo ""
    echo "Response:"
    echo "$body" | jq .
    
    echo ""
    log_info "Monitor the posts table for status updates:"
    log_info "  psql \$KQ_DB_URL -c \"SELECT id, status, created_at FROM posts WHERE id = '$post_id';\""
}

main() {
    echo "=============================================="
    echo "KoreNet Force Post Now"
    echo "Version: 7.7.7"
    echo "=============================================="
    echo ""
    
    validate_inputs
    
    log_info "Configuration:"
    log_info "  KOREGLOBAL_URL: $KOREGLOBAL_URL"
    log_info "  LIQUIDITY_TOKEN: $LIQUIDITY_TOKEN"
    log_info "  FLOWS: $FLOWS"
    log_info "  PRIORITY: $PRIORITY"
    log_info "  MIRROR_RETRY: $MIRROR_RETRY"
    echo ""
    
    force_broadcast
}

main "$@"
