#!/bin/bash
# RETIRED (PostgreSQL retirement): PG-era ops tooling targeting a decommissioned
# in-cluster PostgreSQL. KoreNetProd (Azure SQL) is authoritative; provenance only - do not run.
echo "RETIRED: PostgreSQL-era tool - provenance only, cannot run." >&2
exit 13

# KoreNet Production Testing Suite
# Comprehensive testing including unit, integration, security, and load tests

set -euo pipefail

# Configuration
NAMESPACE="korenet"
TIMEOUT=300
LOAD_TEST_DURATION=300
LOAD_TEST_VUS=100

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Test result tracking
TESTS_PASSED=0
TESTS_FAILED=0
TOTAL_TESTS=0

record_test_result() {
    local test_name="$1"
    local result="$2"
    
    TOTAL_TESTS=$((TOTAL_TESTS + 1))
    
    if [[ "$result" == "PASS" ]]; then
        TESTS_PASSED=$((TESTS_PASSED + 1))
        log_success "✓ $test_name"
    else
        TESTS_FAILED=$((TESTS_FAILED + 1))
        log_error "✗ $test_name"
    fi
}

# Health Check Tests
test_service_health() {
    log_info "Testing service health endpoints..."
    
    local services=("auth" "payment" "settlement" "compliance" "audit" "notification" "risk" "reporting" "config" "health")
    
    for service in "${services[@]}"; do
        local service_name="${service}-service"
        
        if kubectl get service "$service_name" -n "$NAMESPACE" >/dev/null 2>&1; then
            local port=$(kubectl get service "$service_name" -n "$NAMESPACE" -o jsonpath='{.spec.ports[0].port}')
            
            # Port forward for testing
            kubectl port-forward -n "$NAMESPACE" "service/$service_name" "8080:$port" >/dev/null 2>&1 &
            local port_forward_pid=$!
            sleep 2
            
            # Test health endpoint
            if curl -f http://localhost:8080/health/ready >/dev/null 2>&1; then
                record_test_result "Service Health: $service" "PASS"
            else
                record_test_result "Service Health: $service" "FAIL"
            fi
            
            # Cleanup
            kill $port_forward_pid >/dev/null 2>&1 || true
        else
            record_test_result "Service Health: $service" "FAIL"
        fi
    done
}

# Database Connectivity Tests
test_database_connectivity() {
    log_info "Testing database connectivity..."
    
    # PostgreSQL Test
    if kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=postgresql >/dev/null 2>&1; then
        local pg_pod=$(kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=postgresql -o jsonpath='{.items[0].metadata.name}')
        if kubectl exec -n "$NAMESPACE" "$pg_pod" -- psql -U postgres -d korenet -c "SELECT 1;" >/dev/null 2>&1; then
            record_test_result "PostgreSQL Connectivity" "PASS"
        else
            record_test_result "PostgreSQL Connectivity" "FAIL"
        fi
    else
        record_test_result "PostgreSQL Connectivity" "FAIL"
    fi
    
    # Redis Test
    if kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=redis >/dev/null 2>&1; then
        local redis_pod=$(kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=redis-master -o jsonpath='{.items[0].metadata.name}')
        if kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli ping | grep -q "PONG"; then
            record_test_result "Redis Connectivity" "PASS"
        else
            record_test_result "Redis Connectivity" "FAIL"
        fi
    else
        record_test_result "Redis Connectivity" "FAIL"
    fi
    
    # MongoDB Test
    if kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=mongodb >/dev/null 2>&1; then
        local mongo_pod=$(kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=mongodb -o jsonpath='{.items[0].metadata.name}')
        if kubectl exec -n "$NAMESPACE" "$mongo_pod" -- mongosh --eval "db.runCommand('ping')" >/dev/null 2>&1; then
            record_test_result "MongoDB Connectivity" "PASS"
        else
            record_test_result "MongoDB Connectivity" "FAIL"
        fi
    else
        record_test_result "MongoDB Connectivity" "FAIL"
    fi
}

# Authentication Tests
test_authentication() {
    log_info "Testing authentication flows..."
    
    # JWT Token Generation Test
    local auth_endpoint="http://localhost:8080/auth/login"
    kubectl port-forward -n "$NAMESPACE" service/auth-service 8080:8081 >/dev/null 2>&1 &
    local port_forward_pid=$!
    sleep 2
    
    # Test login endpoint
    local login_response=$(curl -s -X POST \
        -H "Content-Type: application/json" \
<<<<<<< origin/main
        -d '{"username":"testuser","password":"testpass"}' \
=======
        -d '{"username":"testuser","password":"REDACTED_ROTATE"}' \
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "$auth_endpoint" || echo "ERROR")
    
    if [[ "$login_response" != "ERROR" ]] && echo "$login_response" | grep -q "token"; then
        record_test_result "JWT Token Generation" "PASS"
        
        # Extract token for further tests
        local token=$(echo "$login_response" | jq -r '.token' 2>/dev/null || echo "")
        
        if [[ -n "$token" && "$token" != "null" ]]; then
            # Test token validation
            local validate_response=$(curl -s -H "Authorization: Bearer $token" \
                "http://localhost:8080/auth/validate" || echo "ERROR")
                
            if [[ "$validate_response" != "ERROR" ]]; then
                record_test_result "JWT Token Validation" "PASS"
            else
                record_test_result "JWT Token Validation" "FAIL"
            fi
        else
            record_test_result "JWT Token Validation" "FAIL"
        fi
    else
        record_test_result "JWT Token Generation" "FAIL"
        record_test_result "JWT Token Validation" "FAIL"
    fi
    
    kill $port_forward_pid >/dev/null 2>&1 || true
}

# Payment Processing Tests
test_payment_processing() {
    log_info "Testing payment processing workflows..."
    
    kubectl port-forward -n "$NAMESPACE" service/payment-service 8082:8082 >/dev/null 2>&1 &
    local port_forward_pid=$!
    sleep 2
    
    # Test payment initiation
    local payment_request='{
        "amount": 100.00,
        "currency": "USD",
        "from_account": "test-sender",
        "to_account": "test-receiver",
        "reference": "TEST-'$(date +%s)'"
    }'
    
    local payment_response=$(curl -s -X POST \
        -H "Content-Type: application/json" \
        -d "$payment_request" \
        "http://localhost:8082/payments/initiate" || echo "ERROR")
    
    if [[ "$payment_response" != "ERROR" ]] && echo "$payment_response" | grep -q "payment_id"; then
        record_test_result "Payment Initiation" "PASS"
        
        # Extract payment ID for status check
        local payment_id=$(echo "$payment_response" | jq -r '.payment_id' 2>/dev/null || echo "")
        
        if [[ -n "$payment_id" && "$payment_id" != "null" ]]; then
            # Test payment status check
            local status_response=$(curl -s "http://localhost:8082/payments/$payment_id/status" || echo "ERROR")
            
            if [[ "$status_response" != "ERROR" ]]; then
                record_test_result "Payment Status Check" "PASS"
            else
                record_test_result "Payment Status Check" "FAIL"
            fi
        else
            record_test_result "Payment Status Check" "FAIL"
        fi
    else
        record_test_result "Payment Initiation" "FAIL"
        record_test_result "Payment Status Check" "FAIL"
    fi
    
    kill $port_forward_pid >/dev/null 2>&1 || true
}

# Settlement Engine Tests
test_settlement_engine() {
    log_info "Testing settlement engine..."
    
    kubectl port-forward -n "$NAMESPACE" service/settlement-service 8083:8083 >/dev/null 2>&1 &
    local port_forward_pid=$!
    sleep 2
    
    # Test settlement calculation
    local settlement_request='{
        "transactions": [
            {"amount": 100.00, "currency": "USD", "from": "bank1", "to": "bank2"},
            {"amount": 50.00, "currency": "USD", "from": "bank2", "to": "bank1"}
        ]
    }'
    
    local settlement_response=$(curl -s -X POST \
        -H "Content-Type: application/json" \
        -d "$settlement_request" \
        "http://localhost:8083/settlement/calculate" || echo "ERROR")
    
    if [[ "$settlement_response" != "ERROR" ]] && echo "$settlement_response" | grep -q "net_settlement"; then
        record_test_result "Settlement Calculation" "PASS"
    else
        record_test_result "Settlement Calculation" "FAIL"
    fi
    
    # Test blockchain integration
    local blockchain_response=$(curl -s "http://localhost:8083/blockchain/status" || echo "ERROR")
    
    if [[ "$blockchain_response" != "ERROR" ]] && echo "$blockchain_response" | grep -q "connected"; then
        record_test_result "Blockchain Integration" "PASS"
    else
        record_test_result "Blockchain Integration" "FAIL"
    fi
    
    kill $port_forward_pid >/dev/null 2>&1 || true
}

# Compliance Tests
test_compliance() {
    log_info "Testing compliance checks..."
    
    kubectl port-forward -n "$NAMESPACE" service/compliance-service 8084:8084 >/dev/null 2>&1 &
    local port_forward_pid=$!
    sleep 2
    
    # Test AML screening
    local aml_request='{
        "customer_id": "test-customer-001",
        "transaction_amount": 10000.00,
        "transaction_currency": "USD",
        "destination_country": "US"
    }'
    
    local aml_response=$(curl -s -X POST \
        -H "Content-Type: application/json" \
        -d "$aml_request" \
        "http://localhost:8084/compliance/aml-check" || echo "ERROR")
    
    if [[ "$aml_response" != "ERROR" ]] && echo "$aml_response" | grep -q "risk_score"; then
        record_test_result "AML Screening" "PASS"
    else
        record_test_result "AML Screening" "FAIL"
    fi
    
    # Test sanctions screening
    local sanctions_response=$(curl -s -X POST \
        -H "Content-Type: application/json" \
        -d '{"entity_name": "Test Entity", "country": "US"}' \
        "http://localhost:8084/compliance/sanctions-check" || echo "ERROR")
    
    if [[ "$sanctions_response" != "ERROR" ]] && echo "$sanctions_response" | grep -q "status"; then
        record_test_result "Sanctions Screening" "PASS"
    else
        record_test_result "Sanctions Screening" "FAIL"
    fi
    
    kill $port_forward_pid >/dev/null 2>&1 || true
}

# Security Tests
test_security() {
    log_info "Testing security configurations..."
    
    # Test TLS/SSL endpoints
    local api_gateway_ip=$(kubectl get service korenet-api-gateway -n "$NAMESPACE" -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "")
    
    if [[ -n "$api_gateway_ip" ]]; then
        if curl -k -s "https://$api_gateway_ip/health" >/dev/null 2>&1; then
            record_test_result "HTTPS/TLS Endpoint" "PASS"
        else
            record_test_result "HTTPS/TLS Endpoint" "FAIL"
        fi
    else
        record_test_result "HTTPS/TLS Endpoint" "FAIL"
    fi
    
    # Test network policies
    local netpol_count=$(kubectl get networkpolicies -n "$NAMESPACE" --no-headers | wc -l)
    if [[ "$netpol_count" -gt 0 ]]; then
        record_test_result "Network Policies" "PASS"
    else
        record_test_result "Network Policies" "FAIL"
    fi
    
    # Test pod security contexts
    local pods_with_security_context=0
    local total_pods=0
    
    while IFS= read -r pod; do
        total_pods=$((total_pods + 1))
        if kubectl get pod "$pod" -n "$NAMESPACE" -o jsonpath='{.spec.securityContext.runAsNonRoot}' | grep -q "true"; then
            pods_with_security_context=$((pods_with_security_context + 1))
        fi
    done < <(kubectl get pods -n "$NAMESPACE" -o jsonpath='{.items[*].metadata.name}')
    
    if [[ "$total_pods" -gt 0 ]] && [[ "$pods_with_security_context" -eq "$total_pods" ]]; then
        record_test_result "Pod Security Contexts" "PASS"
    else
        record_test_result "Pod Security Contexts" "FAIL"
    fi
}

# Load Testing
test_load_performance() {
    log_info "Running load tests..."
    
    # Check if k6 is available
    if ! command -v k6 >/dev/null 2>&1; then
        log_warning "k6 not found, skipping load tests"
        record_test_result "Load Test Setup" "FAIL"
        return
    fi
    
    # Create k6 load test script
    cat > /tmp/korenet-load-test.js << 'EOF'
import http from 'k6/http';
import { check, sleep } from 'k6';

export let options = {
    stages: [
        { duration: '30s', target: 10 },
        { duration: '1m', target: 50 },
        { duration: '2m', target: 100 },
        { duration: '30s', target: 0 },
    ],
    thresholds: {
        http_req_duration: ['p(95)<500'],
        http_req_failed: ['rate<0.1'],
    },
};

export default function() {
    // Test health endpoint
    let healthResponse = http.get('http://localhost:8080/health');
    check(healthResponse, {
        'health check status is 200': (r) => r.status === 200,
    });

    // Test auth endpoint
    let authPayload = JSON.stringify({
        username: 'testuser',
<<<<<<< origin/main
        password: 'testpass'
=======
        password: 'REDACTED_ROTATE'
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    });
    
    let authResponse = http.post('http://localhost:8081/auth/login', authPayload, {
        headers: { 'Content-Type': 'application/json' },
    });
    
    check(authResponse, {
        'auth status is 200': (r) => r.status === 200,
    });
    
    sleep(1);
}
EOF
    
    # Port forward services for load testing
    kubectl port-forward -n "$NAMESPACE" service/health-service 8080:8090 >/dev/null 2>&1 &
    local health_pf_pid=$!
    
    kubectl port-forward -n "$NAMESPACE" service/auth-service 8081:8081 >/dev/null 2>&1 &
    local auth_pf_pid=$!
    
    sleep 5
    
    # Run load test
    if k6 run /tmp/korenet-load-test.js >/dev/null 2>&1; then
        record_test_result "Load Test Execution" "PASS"
    else
        record_test_result "Load Test Execution" "FAIL"
    fi
    
    # Cleanup
    kill $health_pf_pid $auth_pf_pid >/dev/null 2>&1 || true
    rm -f /tmp/korenet-load-test.js
}

# Integration Tests
test_end_to_end_flow() {
    log_info "Testing end-to-end payment flow..."
    
    # This would typically involve:
    # 1. User authentication
    # 2. Payment initiation
    # 3. Compliance checks
    # 4. Settlement processing
    # 5. Audit logging
    
    # For now, we'll do a simplified version
    local flow_success=true
    
    # Step 1: Authentication
    kubectl port-forward -n "$NAMESPACE" service/auth-service 8081:8081 >/dev/null 2>&1 &
    local auth_pf_pid=$!
    sleep 2
    
    local token_response=$(curl -s -X POST \
        -H "Content-Type: application/json" \
<<<<<<< origin/main
        -d '{"username":"testuser","password":"testpass"}' \
=======
        -d '{"username":"testuser","password":"REDACTED_ROTATE"}' \
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "http://localhost:8081/auth/login" || echo "ERROR")
    
    if [[ "$token_response" == "ERROR" ]] || ! echo "$token_response" | grep -q "token"; then
        flow_success=false
    fi
    
    kill $auth_pf_pid >/dev/null 2>&1 || true
    
    # Step 2: Payment Processing
    if [[ "$flow_success" == "true" ]]; then
        kubectl port-forward -n "$NAMESPACE" service/payment-service 8082:8082 >/dev/null 2>&1 &
        local payment_pf_pid=$!
        sleep 2
        
        local payment_response=$(curl -s -X POST \
            -H "Content-Type: application/json" \
            -d '{"amount":100,"currency":"USD","from_account":"test1","to_account":"test2"}' \
            "http://localhost:8082/payments/initiate" || echo "ERROR")
        
        if [[ "$payment_response" == "ERROR" ]] || ! echo "$payment_response" | grep -q "payment_id"; then
            flow_success=false
        fi
        
        kill $payment_pf_pid >/dev/null 2>&1 || true
    fi
    
    if [[ "$flow_success" == "true" ]]; then
        record_test_result "End-to-End Payment Flow" "PASS"
    else
        record_test_result "End-to-End Payment Flow" "FAIL"
    fi
}

# Monitoring Tests
test_monitoring_stack() {
    log_info "Testing monitoring and observability..."
    
    # Test Prometheus
    if kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=prometheus >/dev/null 2>&1; then
        local prometheus_pod=$(kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=prometheus -o jsonpath='{.items[0].metadata.name}')
        if kubectl get pod "$prometheus_pod" -n "$NAMESPACE" -o jsonpath='{.status.phase}' | grep -q "Running"; then
            record_test_result "Prometheus Availability" "PASS"
        else
            record_test_result "Prometheus Availability" "FAIL"
        fi
    else
        record_test_result "Prometheus Availability" "FAIL"
    fi
    
    # Test Grafana
    if kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=grafana >/dev/null 2>&1; then
        local grafana_pod=$(kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=grafana -o jsonpath='{.items[0].metadata.name}')
        if kubectl get pod "$grafana_pod" -n "$NAMESPACE" -o jsonpath='{.status.phase}' | grep -q "Running"; then
            record_test_result "Grafana Availability" "PASS"
        else
            record_test_result "Grafana Availability" "FAIL"
        fi
    else
        record_test_result "Grafana Availability" "FAIL"
    fi
    
    # Test Jaeger (if enabled)
    if kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=jaeger >/dev/null 2>&1; then
        local jaeger_pod=$(kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=jaeger -o jsonpath='{.items[0].metadata.name}')
        if kubectl get pod "$jaeger_pod" -n "$NAMESPACE" -o jsonpath='{.status.phase}' | grep -q "Running"; then
            record_test_result "Jaeger Tracing" "PASS"
        else
            record_test_result "Jaeger Tracing" "FAIL"
        fi
    else
        log_warning "Jaeger not found, skipping tracing test"
    fi
}

# Resource Utilization Tests
test_resource_utilization() {
    log_info "Testing resource utilization..."
    
    # Check CPU and memory usage
    local high_cpu_pods=0
    local high_memory_pods=0
    local total_pods=0
    
    while IFS= read -r pod; do
        total_pods=$((total_pods + 1))
        
        # Get CPU usage (this is a simplified check)
        local cpu_usage=$(kubectl top pod "$pod" -n "$NAMESPACE" --no-headers 2>/dev/null | awk '{print $2}' | sed 's/m//' || echo "0")
        local memory_usage=$(kubectl top pod "$pod" -n "$NAMESPACE" --no-headers 2>/dev/null | awk '{print $3}' | sed 's/Mi//' || echo "0")
        
        if [[ "$cpu_usage" -gt 500 ]]; then
            high_cpu_pods=$((high_cpu_pods + 1))
        fi
        
        if [[ "$memory_usage" -gt 1000 ]]; then
            high_memory_pods=$((high_memory_pods + 1))
        fi
        
    done < <(kubectl get pods -n "$NAMESPACE" -o jsonpath='{.items[*].metadata.name}')
    
    # Check if resource usage is within acceptable limits
    local cpu_threshold=$((total_pods / 2))  # Allow 50% of pods to have high CPU
    local memory_threshold=$((total_pods / 2))  # Allow 50% of pods to have high memory
    
    if [[ "$high_cpu_pods" -le "$cpu_threshold" ]]; then
        record_test_result "CPU Utilization Within Limits" "PASS"
    else
        record_test_result "CPU Utilization Within Limits" "FAIL"
    fi
    
    if [[ "$high_memory_pods" -le "$memory_threshold" ]]; then
        record_test_result "Memory Utilization Within Limits" "PASS"
    else
        record_test_result "Memory Utilization Within Limits" "FAIL"
    fi
}

# Main test execution
main() {
    log_info "Starting KoreNet Production Test Suite..."
    log_info "Target Namespace: $NAMESPACE"
    log_info "Timeout: ${TIMEOUT}s"
    echo
    
    # Verify namespace exists
    if ! kubectl get namespace "$NAMESPACE" >/dev/null 2>&1; then
        log_error "Namespace '$NAMESPACE' does not exist"
        exit 1
    fi
    
    # Verify basic connectivity
    if ! kubectl get pods -n "$NAMESPACE" >/dev/null 2>&1; then
        log_error "Cannot connect to Kubernetes cluster or access namespace '$NAMESPACE'"
        exit 1
    fi
    
    # Run test suites
    test_service_health
    test_database_connectivity
    test_authentication
    test_payment_processing
    test_settlement_engine
    test_compliance
    test_security
    test_monitoring_stack
    test_resource_utilization
    test_end_to_end_flow
    test_load_performance
    
    # Test summary
    echo
    log_info "=== Test Summary ==="
    log_info "Total Tests: $TOTAL_TESTS"
    log_success "Passed: $TESTS_PASSED"
    log_error "Failed: $TESTS_FAILED"
    
    local success_rate=$((TESTS_PASSED * 100 / TOTAL_TESTS))
    log_info "Success Rate: ${success_rate}%"
    
    if [[ "$TESTS_FAILED" -eq 0 ]]; then
        log_success "🎉 All tests passed! KoreNet production deployment is healthy."
        exit 0
    else
        log_error "❌ Some tests failed. Please review the results and fix issues before proceeding."
        exit 1
    fi
}

# Execute main function
main "$@"