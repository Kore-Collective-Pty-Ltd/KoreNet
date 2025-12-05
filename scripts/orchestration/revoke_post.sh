#!/bin/bash
# =============================================================================
# KoreNet Post Revocation Script
# Version: 7.7.7
# Description: Emergency rollback - revokes a post and triggers AUTO-RECOIL
# =============================================================================

set -euo pipefail

# Configuration
KOREORCH_URL="${KOREORCH_URL:-https://kore-orch.korenet.cloud}"
OP_JWT="${OP_JWT:-}"
POST_ID="${1:-}"
REASON="${2:-rollback}"
OPERATOR="${3:-ops@korenet.cloud}"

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
Usage: $0 <POST_ID> [REASON] [OPERATOR]

Arguments:
  POST_ID     Post ID to revoke (required)
  REASON      Reason for revocation (default: rollback)
  OPERATOR    Operator email (default: ops@korenet.cloud)

Environment Variables:
  KOREORCH_URL  KoreOrch service URL (default: https://kore-orch.korenet.cloud)
  OP_JWT        Operator JWT token (required)

WARNING:
  This creates reversal instructions and triggers the AUTO-RECOIL failsafe
  to attempt reversal on counterparties. Legal/regulatory constraints may apply.

Examples:
  $0 POST-abc123
  $0 POST-abc123 "compliance_issue" "compliance@korenet.cloud"

EOF
    exit 1
}

validate_inputs() {
    if [[ -z "$POST_ID" ]]; then
        log_error "POST_ID is required"
        usage
    fi

    if [[ -z "$OP_JWT" ]]; then
        log_error "OP_JWT environment variable is required"
        exit 1
    fi
}

confirm_revocation() {
    echo ""
    log_warn "=============================================="
    log_warn "WARNING: POST REVOCATION"
    log_warn "=============================================="
    log_warn "This action will:"
    log_warn "  1. Mark post $POST_ID as REVOKED"
    log_warn "  2. Create reversal instructions"
    log_warn "  3. Trigger AUTO-RECOIL failsafe"
    log_warn "  4. Attempt reversal on counterparties"
    log_warn ""
    log_warn "Legal/regulatory constraints may apply!"
    log_warn "=============================================="
    echo ""
    
    read -p "Are you sure you want to proceed? (yes/no): " confirm
    
    if [[ "$confirm" != "yes" ]]; then
        log_info "Revocation cancelled"
        exit 0
    fi
}

revoke_post() {
    log_info "Initiating post revocation..."
    
    local response
    response=$(curl -s -w "\n%{http_code}" -X POST "${KOREORCH_URL}/api/v1/revoke" \
        -H "Authorization: Bearer ${OP_JWT}" \
        -H "Content-Type: application/json" \
        -d "{
            \"post_id\": \"${POST_ID}\",
            \"reason\": \"${REASON}\",
            \"operator\": \"${OPERATOR}\"
        }")
    
    local http_code
    http_code=$(echo "$response" | tail -n1)
    local body
    body=$(echo "$response" | sed '$d')
    
    if [[ "$http_code" -ne 200 && "$http_code" -ne 201 && "$http_code" -ne 202 ]]; then
        log_error "Revocation failed. HTTP $http_code"
        echo "$body" | jq . 2>/dev/null || echo "$body"
        exit 1
    fi
    
    local revocation_id
    revocation_id=$(echo "$body" | jq -r '.revocation_id // .id')
    local status
    status=$(echo "$body" | jq -r '.status')
    local auto_recoil
    auto_recoil=$(echo "$body" | jq -r '.auto_recoil_triggered // false')
    
    log_success "Revocation initiated!"
    log_success "  Revocation ID: $revocation_id"
    log_success "  Status: $status"
    log_success "  AUTO-RECOIL triggered: $auto_recoil"
    echo ""
    echo "Response:"
    echo "$body" | jq .
}

main() {
    echo "=============================================="
    echo "KoreNet Post Revocation"
    echo "Version: 7.7.7"
    echo "=============================================="
    echo ""
    
    validate_inputs
    
    log_info "Configuration:"
    log_info "  KOREORCH_URL: $KOREORCH_URL"
    log_info "  POST_ID: $POST_ID"
    log_info "  REASON: $REASON"
    log_info "  OPERATOR: $OPERATOR"
    
    confirm_revocation
    
    revoke_post
    
    echo ""
    log_info "Monitor revocation status in the revocations table"
    log_info "Check counterparty responses for reversal confirmation"
}

main "$@"
