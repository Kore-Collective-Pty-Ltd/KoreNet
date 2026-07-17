#!/bin/bash


set -euo pipefail

API_BASE_URL="${KORENET_API_URL:-http://localhost:8080}"
CHECK_INTERVAL="${CHECK_INTERVAL_MINUTES:-10}"
LOG_DIR="/var/log/korenet/payment-integrity"
ALERT_WEBHOOK="${ALERT_WEBHOOK_URL:-}"

EXPECTED=(
    "/api/v1/payment/execute"
    "/api/v1/payment/refund"
    "/api/v1/payment/status"
    "/api/v1/payment/settlement"
    "/api/v1/payment/reconciliation"
)

mkdir -p "$LOG_DIR"

log_info() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] INFO: $*" | tee -a "$LOG_DIR/integrity.log"
}

log_warn() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] WARN: $*" | tee -a "$LOG_DIR/integrity.log"
}

log_error() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $*" | tee -a "$LOG_DIR/integrity.log"
}

send_alert() {
    local severity=$1
    local message=$2
    
    log_error "ALERT [$severity]: $message"
    
    if [ -n "$ALERT_WEBHOOK" ]; then
        curl -s -X POST "$ALERT_WEBHOOK" \
            -H "Content-Type: application/json" \
            -d "{\"severity\":\"$severity\",\"message\":\"$message\",\"timestamp\":\"$(date -Iseconds)\"}" \
            > /dev/null 2>&1 || true
    fi
}

check_endpoint() {
    local endpoint=$1
    local url="${API_BASE_URL}${endpoint}"
    
    response=$(curl -s -o /dev/null -w "%{http_code}" "$url" 2>/dev/null || echo "000")
    
    case $response in
        200|401|405)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

log_info "Payment Integrity Check started - checking every $CHECK_INTERVAL minutes"
log_info "Monitoring endpoints: ${EXPECTED[*]}"

while true; do
    all_healthy=true
    missing_endpoints=()
    
    for endpoint in "${EXPECTED[@]}"; do
        if ! check_endpoint "$endpoint"; then
            all_healthy=false
            missing_endpoints+=("$endpoint")
            log_warn "Endpoint not responding: $endpoint"
        fi
    done
    
    if [ "$all_healthy" = true ]; then
        log_info "All payment endpoints healthy (${#EXPECTED[@]}/${#EXPECTED[@]})"
    else
        send_alert "HIGH" "Missing payment endpoints: ${missing_endpoints[*]}"
    fi
    
    if curl -s "${API_BASE_URL}/api/v1/payment/health" | grep -q "PaymentExecution"; then
        log_info "Payment Execution Service health check passed"
    else
        send_alert "CRITICAL" "Payment Execution Service health check failed"
    fi
    
    sleep $((CHECK_INTERVAL * 60))
done
