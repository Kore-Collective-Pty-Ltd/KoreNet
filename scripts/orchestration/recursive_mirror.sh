#!/bin/bash
# =============================================================================
# KoreNet Recursive Mirror Escalation Script
# Version: 7.7.7
# Description: Triggers recursive mirror for stalled posts
# =============================================================================

set -euo pipefail

# Configuration
KOREGLOBAL_URL="${KOREGLOBAL_URL:-https://koreglobal.korenet.cloud}"
OP_JWT="${OP_JWT:-}"
POST_ID="${1:-}"
MAX_ATTEMPTS="${2:-5}"
BACKOFF_MS="${3:-2000}"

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
Usage: $0 <POST_ID> [MAX_ATTEMPTS] [BACKOFF_MS]

Arguments:
  POST_ID       Post ID to trigger recursive mirror for (required)
  MAX_ATTEMPTS  Maximum retry attempts (default: 5)
  BACKOFF_MS    Backoff between attempts in milliseconds (default: 2000)

Environment Variables:
  KOREGLOBAL_URL  KoreGlobal service URL (default: https://koreglobal.korenet.cloud)
  OP_JWT          Operator JWT token (required)

Description:
  This script triggers the recursive mirror escalation for stalled posts.
  KoreGlobal will:
    - Try alternative routes
    - Increase broadcast TTL
    - Attempt mirror reconciliation with nodes that previously failed

Examples:
  $0 POST-abc123
  $0 POST-abc123 10 5000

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

    # Validate post ID format
    if ! [[ "$POST_ID" =~ ^POST- ]]; then
        log_warn "Post ID does not start with 'POST-' prefix. Proceeding anyway."
    fi
}

trigger_recursive_mirror() {
    log_info "Triggering recursive mirror escalation..."
    
    local response
    response=$(curl -s -w "\n%{http_code}" -X POST "${KOREGLOBAL_URL}/api/v1/recursive-mirror" \
        -H "Authorization: Bearer ${OP_JWT}" \
        -H "Content-Type: application/json" \
        -d "{
            \"post_id\": \"${POST_ID}\",
            \"max_attempts\": ${MAX_ATTEMPTS},
            \"backoff_ms\": ${BACKOFF_MS}
        }")
    
    local http_code
    http_code=$(echo "$response" | tail -n1)
    local body
    body=$(echo "$response" | sed '$d')
    
    if [[ "$http_code" -ne 200 && "$http_code" -ne 201 && "$http_code" -ne 202 ]]; then
        log_error "Recursive mirror trigger failed. HTTP $http_code"
        echo "$body" | jq . 2>/dev/null || echo "$body"
        exit 1
    fi
    
    local status
    status=$(echo "$body" | jq -r '.status')
    local attempt_id
    attempt_id=$(echo "$body" | jq -r '.attempt_id // .id')
    
    log_success "Recursive mirror triggered!"
    log_success "  Attempt ID: $attempt_id"
    log_success "  Status: $status"
    echo ""
    echo "Response:"
    echo "$body" | jq .
}

monitor_recursive_mirror() {
    log_info "Monitoring recursive mirror progress..."
    
    local max_wait=60
    local wait_count=0
    local wait_interval=5
    
    while [[ $wait_count -lt $max_wait ]]; do
        local response
        response=$(curl -s -X GET "${KOREGLOBAL_URL}/api/v1/post/${POST_ID}" \
            -H "Authorization: Bearer ${OP_JWT}")
        
        local status
        status=$(echo "$response" | jq -r '.status')
        local retry_count
        retry_count=$(echo "$response" | jq -r '.retry_count // 0')
        
        case "$status" in
            "settled")
                log_success "Post settled successfully after recursive mirror!"
                echo "$response" | jq .
                return 0
                ;;
            "failed"|"revoked")
                log_error "Post failed with status: $status"
                echo "$response" | jq .
                return 1
                ;;
            "broadcasting"|"stalled")
                log_info "Status: $status, Retry count: $retry_count (waiting $wait_count/$max_wait)"
                ;;
            *)
                log_warn "Unknown status: $status"
                ;;
        esac
        
        ((wait_count+=wait_interval))
        sleep $wait_interval
    done
    
    log_warn "Monitoring timed out. Check post status manually."
    return 1
}

main() {
    echo "=============================================="
    echo "KoreNet Recursive Mirror Escalation"
    echo "Version: 7.7.7"
    echo "=============================================="
    echo ""
    
    validate_inputs
    
    log_info "Configuration:"
    log_info "  KOREGLOBAL_URL: $KOREGLOBAL_URL"
    log_info "  POST_ID: $POST_ID"
    log_info "  MAX_ATTEMPTS: $MAX_ATTEMPTS"
    log_info "  BACKOFF_MS: $BACKOFF_MS"
    echo ""
    
    trigger_recursive_mirror
    echo ""
    
    if monitor_recursive_mirror; then
        log_success "Recursive mirror completed successfully!"
        exit 0
    else
        log_error "Recursive mirror did not resolve the issue"
        log_info "Consider checking:"
        log_info "  - Route table configuration (GET /routes)"
        log_info "  - Firewall/NAT issues"
        log_info "  - mTLS handshake between services"
        log_info "  - Counterparty error codes"
        exit 1
    fi
}

main "$@"
