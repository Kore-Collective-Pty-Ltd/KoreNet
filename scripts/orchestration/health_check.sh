#!/bin/bash
# =============================================================================
# KoreNet Health Check Script
# Version: 7.7.7
# Description: Validates health of korequantum, koreglobal, koreaudit, kore-orch
# =============================================================================

set -euo pipefail

# Configuration
KOREQUANTUM_URL="${KOREQUANTUM_URL:-https://korequantum.korenet.cloud}"
KOREGLOBAL_URL="${KOREGLOBAL_URL:-https://koreglobal.korenet.cloud}"
KOREAUDIT_URL="${KOREAUDIT_URL:-https://koreaudit.korenet.cloud}"
KOREORCH_URL="${KOREORCH_URL:-https://kore-orch.korenet.cloud}"
DB_URL="${DB_URL:-}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[OK]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[FAIL]${NC} $1"; }

# Track overall status
OVERALL_STATUS=0

check_service_health() {
    local service_name="$1"
    local service_url="$2"
    
    log_info "Checking $service_name..."
    
    # Check liveness
    local liveness_response
    liveness_response=$(curl -s -o /dev/null -w "%{http_code}" "${service_url}/health/liveness" 2>/dev/null || echo "000")
    
    if [[ "$liveness_response" == "200" ]]; then
        log_success "$service_name liveness: OK"
    else
        log_error "$service_name liveness: FAILED (HTTP $liveness_response)"
        OVERALL_STATUS=1
    fi
    
    # Check readiness
    local readiness_response
    readiness_response=$(curl -s -o /dev/null -w "%{http_code}" "${service_url}/health/readiness" 2>/dev/null || echo "000")
    
    if [[ "$readiness_response" == "200" ]]; then
        log_success "$service_name readiness: OK"
    else
        log_error "$service_name readiness: FAILED (HTTP $readiness_response)"
        OVERALL_STATUS=1
    fi
    
    # Check general health
    local health_response
    health_response=$(curl -s "${service_url}/health" 2>/dev/null || echo "{}")
    
    if echo "$health_response" | jq -e '.status == "healthy" or .status == "Healthy"' > /dev/null 2>&1; then
        log_success "$service_name health: Healthy"
    else
        log_warn "$service_name health: $(echo "$health_response" | jq -r '.status // "unknown"')"
    fi
    
    echo ""
}

check_database() {
    log_info "Checking database connectivity..."
    
    if [[ -z "$DB_URL" ]]; then
        log_warn "DB_URL not set, skipping database check"
        return
    fi
    
    # Check recent posts
    local posts_count
    posts_count=$(psql "$DB_URL" -t -c "SELECT COUNT(*) FROM posts WHERE created_at > NOW() - INTERVAL '1 hour';" 2>/dev/null || echo "-1")
    
    if [[ "$posts_count" -ge 0 ]]; then
        log_success "Database connectivity: OK"
        log_info "  Posts in last hour: $posts_count"
    else
        log_error "Database connectivity: FAILED"
        OVERALL_STATUS=1
    fi
    
    # Check for stalled posts
    local stalled_count
    stalled_count=$(psql "$DB_URL" -t -c "SELECT COUNT(*) FROM posts WHERE status = 'stalled';" 2>/dev/null || echo "0")
    
    if [[ "$stalled_count" -gt 0 ]]; then
        log_warn "Stalled posts detected: $stalled_count"
    else
        log_success "No stalled posts"
    fi
    
    echo ""
}

check_routes() {
    log_info "Checking route configuration..."
    
    local routes_response
    routes_response=$(curl -s "${KOREGLOBAL_URL}/routes" 2>/dev/null || echo "[]")
    
    local route_count
    route_count=$(echo "$routes_response" | jq 'length' 2>/dev/null || echo "0")
    
    if [[ "$route_count" -gt 0 ]]; then
        log_success "Routes configured: $route_count"
        
        # Check for Beijing anchor route
        local beijing_route
        beijing_route=$(echo "$routes_response" | jq '.[] | select(.source_zone == "BEIJING" or .name | contains("BEIJING"))' 2>/dev/null)
        
        if [[ -n "$beijing_route" ]]; then
            log_success "Beijing anchor route: Found"
        else
            log_warn "Beijing anchor route: Not found"
        fi
    else
        log_warn "No routes configured"
    fi
    
    echo ""
}

print_summary() {
    echo "=============================================="
    echo "Health Check Summary"
    echo "=============================================="
    
    if [[ $OVERALL_STATUS -eq 0 ]]; then
        log_success "All critical checks passed"
    else
        log_error "Some checks failed - review above for details"
    fi
    
    echo ""
    echo "Service URLs:"
    echo "  KoreQuantum: $KOREQUANTUM_URL"
    echo "  KoreGlobal:  $KOREGLOBAL_URL"
    echo "  KoreAudit:   $KOREAUDIT_URL"
    echo "  KoreOrch:    $KOREORCH_URL"
    echo ""
}

main() {
    echo "=============================================="
    echo "KoreNet Health Check"
    echo "Version: 7.7.7"
    echo "=============================================="
    echo ""
    
    check_service_health "KoreQuantum" "$KOREQUANTUM_URL"
    check_service_health "KoreGlobal" "$KOREGLOBAL_URL"
    check_service_health "KoreAudit" "$KOREAUDIT_URL"
    check_service_health "KoreOrch" "$KOREORCH_URL"
    
    check_database
    check_routes
    
    print_summary
    
    exit $OVERALL_STATUS
}

main "$@"
