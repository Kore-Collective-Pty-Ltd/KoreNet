#!/bin/bash

# KIP Authentication Recovery Script
# Restores authentication services and resolves identity/authorization issues

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { echo -e "${BLUE}[AUTH-RECOVERY] $1${NC}"; }
success() { echo -e "${GREEN}[AUTH-RECOVERY] ✓ $1${NC}"; }
warning() { echo -e "${YELLOW}[AUTH-RECOVERY] ⚠ $1${NC}"; }
error() { echo -e "${RED}[AUTH-RECOVERY] ✗ $1${NC}"; }

# Configuration
NAMESPACE="${KIP_NAMESPACE:-kip-system}"
VAULT_ENDPOINT="${VAULT_ENDPOINT:-https://vault.kip-system.svc.cluster.local:8200}"
KORECHAIN_ENDPOINT="${KORECHAIN_ENDPOINT:-http://korechain-api.kip-system.svc.cluster.local:8080}"
AUTH_BACKUP_DIR="/tmp/kip-auth-backup-$(date +%Y%m%d-%H%M%S)"
RECOVERY_LOG="/tmp/auth-recovery-$(date +%Y%m%d-%H%M%S).log"

# Service configurations
declare -A SERVICES=(
    ["vault"]="vault:8200"
    ["korechain-api"]="korechain-api:8080"
    ["ull-api"]="ull-api:8080"
    ["lick-service"]="lick-service:8080"
    ["sentinel-webhook"]="sentinel-webhook:9000"
)

# Authentication endpoints to verify
declare -A AUTH_ENDPOINTS=(
    ["vault-health"]="$VAULT_ENDPOINT/v1/sys/health"
    ["vault-auth"]="$VAULT_ENDPOINT/v1/auth/kubernetes/login"
    ["korechain-health"]="$KORECHAIN_ENDPOINT/health"
    ["korechain-auth"]="$KORECHAIN_ENDPOINT/api/v1/auth/verify"
)

# Create recovery audit log
create_audit_log() {
    mkdir -p "$(dirname "$RECOVERY_LOG")"
    cat > "$RECOVERY_LOG" <<EOF
{
  "timestamp": "$(date -u +"%Y-%m-%dT%H:%M:%SZ")",
  "operation": "authentication_recovery",
  "namespace": "$NAMESPACE",
  "operator": "${USER:-unknown}",
  "phase": "initialization",
  "services_checked": [],
  "certificates_renewed": [],
  "secrets_rotated": [],
  "status": "in_progress"
}
EOF
    log "Recovery audit log: $RECOVERY_LOG"
}

# Update audit log
update_audit_log() {
    local key="$1"
    local value="$2"
    
    if command -v jq &> /dev/null; then
        local temp_file=$(mktemp)
        jq ".$key = $value" "$RECOVERY_LOG" > "$temp_file" && mv "$temp_file" "$RECOVERY_LOG"
    fi
}

# Check if kubectl is available and configured
check_kubectl() {
    if ! command -v kubectl &> /dev/null; then
        error "kubectl not found. Please install kubectl first."
        return 1
    fi
    
    if ! kubectl cluster-info &> /dev/null; then
        error "kubectl not connected to cluster. Please configure cluster access."
        return 1
    fi
    
    success "kubectl available and connected"
    return 0
}

# Check namespace exists
check_namespace() {
    log "Checking namespace: $NAMESPACE"
    
    if ! kubectl get namespace "$NAMESPACE" &> /dev/null; then
        warning "Namespace $NAMESPACE not found. Creating..."
        kubectl create namespace "$NAMESPACE"
        kubectl label namespace "$NAMESPACE" name="$NAMESPACE"
    fi
    
    success "Namespace $NAMESPACE ready"
}

# Create backup directory
create_backup() {
    log "Creating authentication backup..."
    mkdir -p "$AUTH_BACKUP_DIR"/{secrets,certificates,configs}
    
    # Backup all secrets in the namespace
    kubectl get secrets -n "$NAMESPACE" -o yaml > "$AUTH_BACKUP_DIR/secrets/all-secrets.yaml" 2>/dev/null || true
    
    # Backup certificates
    kubectl get certificates -n "$NAMESPACE" -o yaml > "$AUTH_BACKUP_DIR/certificates/all-certificates.yaml" 2>/dev/null || true
    
    # Backup service accounts
    kubectl get serviceaccounts -n "$NAMESPACE" -o yaml > "$AUTH_BACKUP_DIR/configs/serviceaccounts.yaml" 2>/dev/null || true
    
    # Backup RBAC
    kubectl get rolebindings,clusterrolebindings -n "$NAMESPACE" -o yaml > "$AUTH_BACKUP_DIR/configs/rbac.yaml" 2>/dev/null || true
    
    success "Backup created: $AUTH_BACKUP_DIR"
}

# Check service health
check_service_health() {
    local service="$1"
    local endpoint="${SERVICES[$service]}"
    
    log "Checking service health: $service"
    
    # Check if pod is running
    local pod_status=$(kubectl get pods -n "$NAMESPACE" -l app="$service" -o jsonpath='{.items[0].status.phase}' 2>/dev/null || echo "NotFound")
    
    if [[ "$pod_status" != "Running" ]]; then
        warning "Service $service not running (status: $pod_status)"
        return 1
    fi
    
    # Check if service is accessible
    if kubectl get service "$service" -n "$NAMESPACE" &> /dev/null; then
        success "Service $service is accessible"
        return 0
    else
        warning "Service $service not accessible"
        return 1
    fi
}

# Verify authentication endpoints
verify_auth_endpoints() {
    log "Verifying authentication endpoints..."
    
    local failed_endpoints=()
    
    for endpoint_name in "${!AUTH_ENDPOINTS[@]}"; do
        local url="${AUTH_ENDPOINTS[$endpoint_name]}"
        log "Testing endpoint: $endpoint_name ($url)"
        
        # Use kubectl port-forward for internal testing
        if [[ "$url" == *"svc.cluster.local"* ]]; then
            # Internal service - use kubectl port-forward
            local service_name=$(echo "$url" | sed 's/.*\/\/\([^:]*\).*/\1/')
            local port=$(echo "$url" | sed 's/.*:\([0-9]*\).*/\1/')
            
            if ! test_internal_endpoint "$service_name" "$port" "$endpoint_name"; then
                failed_endpoints+=("$endpoint_name")
            fi
        else
            # External endpoint - direct curl
            if ! curl -s -k --max-time 10 "$url" &> /dev/null; then
                failed_endpoints+=("$endpoint_name")
                warning "Endpoint $endpoint_name failed: $url"
            else
                success "Endpoint $endpoint_name accessible: $url"
            fi
        fi
    done
    
    if [[ ${#failed_endpoints[@]} -gt 0 ]]; then
        error "Failed endpoints: ${failed_endpoints[*]}"
        return 1
    fi
    
    success "All authentication endpoints verified"
    return 0
}

# Test internal endpoint using port-forward
test_internal_endpoint() {
    local service_name="$1"
    local port="$2"
    local endpoint_name="$3"
    local local_port=$((8000 + RANDOM % 1000))
    
    # Start port-forward in background
    kubectl port-forward -n "$NAMESPACE" "service/$service_name" "$local_port:$port" &> /dev/null &
    local pf_pid=$!
    
    # Wait a moment for port-forward to establish
    sleep 2
    
    # Test the endpoint
    local result=0
    if curl -s --max-time 5 "http://localhost:$local_port/health" &> /dev/null || \
       curl -s --max-time 5 "http://localhost:$local_port/" &> /dev/null; then
        success "Internal endpoint $endpoint_name accessible"
        result=0
    else
        warning "Internal endpoint $endpoint_name failed"
        result=1
    fi
    
    # Clean up port-forward
    kill $pf_pid 2>/dev/null || true
    
    return $result
}

# Rotate service certificates
rotate_certificates() {
    log "Rotating service certificates..."
    
    local rotated_certs=()
    
    # List all certificates in the namespace
    local certs=($(kubectl get certificates -n "$NAMESPACE" -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || echo ""))
    
    if [[ ${#certs[@]} -eq 0 ]]; then
        warning "No certificates found in namespace $NAMESPACE"
        return 0
    fi
    
    for cert in "${certs[@]}"; do
        log "Rotating certificate: $cert"
        
        # Delete and recreate certificate to force renewal
        if kubectl delete certificate "$cert" -n "$NAMESPACE" 2>/dev/null; then
            success "Certificate $cert deleted for renewal"
            rotated_certs+=("$cert")
        else
            warning "Could not delete certificate $cert"
        fi
    done
    
    # Wait for cert-manager to recreate certificates
    if [[ ${#rotated_certs[@]} -gt 0 ]]; then
        log "Waiting for certificate renewal..."
        sleep 10
        
        # Check if certificates are recreated
        for cert in "${rotated_certs[@]}"; do
            local max_wait=60
            local wait_time=0
            
            while [[ $wait_time -lt $max_wait ]]; do
                if kubectl get certificate "$cert" -n "$NAMESPACE" &> /dev/null; then
                    local ready=$(kubectl get certificate "$cert" -n "$NAMESPACE" -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || echo "False")
                    if [[ "$ready" == "True" ]]; then
                        success "Certificate $cert renewed and ready"
                        break
                    fi
                fi
                sleep 5
                ((wait_time += 5))
            done
            
            if [[ $wait_time -ge $max_wait ]]; then
                warning "Certificate $cert renewal timed out"
            fi
        done
    fi
    
    # Update audit log
    if command -v jq &> /dev/null; then
        local certs_json=$(printf '%s\n' "${rotated_certs[@]}" | jq -R . | jq -s .)
        update_audit_log "certificates_renewed" "$certs_json"
    fi
    
    return 0
}

# Rotate service secrets
rotate_secrets() {
    log "Rotating service secrets..."
    
    local rotated_secrets=()
    
    # Define secrets that should be rotated
    local secrets_to_rotate=(
        "vault-keys"
        "korechain-signing-key"
        "ull-db-credentials"
        "service-mesh-certs"
        "api-tokens"
    )
    
    for secret_name in "${secrets_to_rotate[@]}"; do
        if kubectl get secret "$secret_name" -n "$NAMESPACE" &> /dev/null; then
            log "Rotating secret: $secret_name"
            
            # Create new secret with rotated values
            if rotate_individual_secret "$secret_name"; then
                rotated_secrets+=("$secret_name")
                success "Secret $secret_name rotated"
            else
                warning "Could not rotate secret $secret_name"
            fi
        else
            log "Secret $secret_name not found, skipping"
        fi
    done
    
    # Update audit log
    if command -v jq &> /dev/null; then
        local secrets_json=$(printf '%s\n' "${rotated_secrets[@]}" | jq -R . | jq -s .)
        update_audit_log "secrets_rotated" "$secrets_json"
    fi
    
    return 0
}

# Rotate individual secret
rotate_individual_secret() {
    local secret_name="$1"
    
    # Get current secret
    local current_secret=$(kubectl get secret "$secret_name" -n "$NAMESPACE" -o yaml 2>/dev/null)
    
    if [[ -z "$current_secret" ]]; then
        return 1
    fi
    
    # Generate new values based on secret type
    case "$secret_name" in
        "vault-keys")
            generate_vault_keys
            ;;
        "korechain-signing-key")
            generate_signing_key
            ;;
        "ull-db-credentials")
            generate_db_credentials
            ;;
        "service-mesh-certs")
            generate_mesh_certs
            ;;
        "api-tokens")
            generate_api_tokens
            ;;
        *)
            warning "Unknown secret type: $secret_name"
            return 1
            ;;
    esac
    
    return 0
}

# Generate new Vault keys
generate_vault_keys() {
    log "Generating new Vault keys..."
    
    # Generate new unseal keys and root token
    local unseal_key=$(openssl rand -base64 32)
    local root_token=$(openssl rand -hex 32)
    
    kubectl create secret generic vault-keys -n "$NAMESPACE" \
        --from-literal=unseal-key="$unseal_key" \
        --from-literal=root-token="$root_token" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    success "Vault keys generated"
}

# Generate new signing key
generate_signing_key() {
    log "Generating new KoreChain signing key..."
    
    # Generate ECDSA private key
    local private_key=$(openssl ecparam -genkey -name secp256k1 | openssl ec -outform DER | base64 -w 0)
    local key_id=$(openssl rand -hex 16)
    
    kubectl create secret generic korechain-signing-key -n "$NAMESPACE" \
        --from-literal=private-key="$private_key" \
        --from-literal=key-id="$key_id" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    success "KoreChain signing key generated"
}

# Generate new database credentials
generate_db_credentials() {
    log "Generating new ULL database credentials..."
    
    local db_password=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)
    local readonly_password=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)
    
    kubectl create secret generic ull-db-credentials -n "$NAMESPACE" \
        --from-literal=username="ull_user" \
        --from-literal=password="$db_password" \
        --from-literal=readonly-username="ull_readonly" \
        --from-literal=readonly-password="$readonly_password" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    success "Database credentials generated"
}

# Generate new service mesh certificates
generate_mesh_certs() {
    log "Generating new service mesh certificates..."
    
    # This would typically integrate with cert-manager or Istio
    # For now, create placeholder that will be picked up by cert-manager
    kubectl annotate secret service-mesh-certs -n "$NAMESPACE" \
        "cert-manager.io/issuer"="vault-issuer" \
        "cert-manager.io/certificate-name"="service-mesh" \
        --overwrite
    
    success "Service mesh certificates marked for renewal"
}

# Generate new API tokens
generate_api_tokens() {
    log "Generating new API tokens..."
    
    local internal_token=$(openssl rand -hex 32)
    local webhook_token=$(openssl rand -hex 32)
    local monitoring_token=$(openssl rand -hex 32)
    
    kubectl create secret generic api-tokens -n "$NAMESPACE" \
        --from-literal=internal-api-token="$internal_token" \
        --from-literal=webhook-token="$webhook_token" \
        --from-literal=monitoring-token="$monitoring_token" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    success "API tokens generated"
}

# Restart services to pick up new credentials
restart_services() {
    log "Restarting services to pick up new credentials..."
    
    local restarted_services=()
    
    for service in "${!SERVICES[@]}"; do
        log "Restarting service: $service"
        
        if kubectl rollout restart deployment "$service" -n "$NAMESPACE" 2>/dev/null; then
            success "Service $service restarted"
            restarted_services+=("$service")
        elif kubectl rollout restart statefulset "$service" -n "$NAMESPACE" 2>/dev/null; then
            success "StatefulSet $service restarted"
            restarted_services+=("$service")
        else
            warning "Could not restart $service"
        fi
    done
    
    # Wait for rollouts to complete
    log "Waiting for services to become ready..."
    for service in "${restarted_services[@]}"; do
        kubectl rollout status deployment "$service" -n "$NAMESPACE" --timeout=300s 2>/dev/null || \
        kubectl rollout status statefulset "$service" -n "$NAMESPACE" --timeout=300s 2>/dev/null || \
        warning "Service $service rollout may have failed"
    done
    
    success "Service restarts completed"
}

# Verify Vault integration
verify_vault_integration() {
    log "Verifying Vault integration..."
    
    # Check if Vault is unsealed and responding
    local vault_pod=$(kubectl get pods -n "$NAMESPACE" -l app=vault -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$vault_pod" ]]; then
        warning "Vault pod not found"
        return 1
    fi
    
    # Check Vault status
    local vault_status=$(kubectl exec -n "$NAMESPACE" "$vault_pod" -- vault status -format=json 2>/dev/null || echo "{}")
    
    if echo "$vault_status" | jq -e '.sealed == false' &> /dev/null; then
        success "Vault is unsealed and ready"
    else
        warning "Vault is sealed or not ready"
        
        # Attempt to unseal Vault
        log "Attempting to unseal Vault..."
        unseal_vault "$vault_pod"
    fi
    
    # Test Kubernetes auth method
    if kubectl exec -n "$NAMESPACE" "$vault_pod" -- vault auth list | grep -q kubernetes; then
        success "Kubernetes auth method enabled"
    else
        warning "Kubernetes auth method not found"
        configure_vault_kubernetes_auth "$vault_pod"
    fi
    
    return 0
}

# Unseal Vault
unseal_vault() {
    local vault_pod="$1"
    
    # Get unseal key from secret
    local unseal_key=$(kubectl get secret vault-keys -n "$NAMESPACE" -o jsonpath='{.data.unseal-key}' 2>/dev/null | base64 -d || echo "")
    
    if [[ -n "$unseal_key" ]]; then
        kubectl exec -n "$NAMESPACE" "$vault_pod" -- vault operator unseal "$unseal_key" || \
        warning "Could not unseal Vault with provided key"
    else
        warning "Unseal key not found in vault-keys secret"
    fi
}

# Configure Vault Kubernetes auth
configure_vault_kubernetes_auth() {
    local vault_pod="$1"
    
    log "Configuring Vault Kubernetes authentication..."
    
    # Enable Kubernetes auth method
    kubectl exec -n "$NAMESPACE" "$vault_pod" -- vault auth enable kubernetes 2>/dev/null || true
    
    # Configure the auth method
    kubectl exec -n "$NAMESPACE" "$vault_pod" -- vault write auth/kubernetes/config \
        token_reviewer_jwt="$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)" \
        kubernetes_host="https://$KUBERNETES_SERVICE_HOST:$KUBERNETES_SERVICE_PORT" \
        kubernetes_ca_cert="$(cat /var/run/secrets/kubernetes.io/serviceaccount/ca.crt)" 2>/dev/null || \
    warning "Could not configure Kubernetes auth method"
}

# Test end-to-end authentication flow
test_auth_flow() {
    log "Testing end-to-end authentication flow..."
    
    local test_results=()
    
    # Test 1: Service-to-service authentication
    log "Testing service-to-service authentication..."
    if test_service_auth; then
        test_results+=("service-auth:PASS")
    else
        test_results+=("service-auth:FAIL")
    fi
    
    # Test 2: Vault token validation
    log "Testing Vault token validation..."
    if test_vault_tokens; then
        test_results+=("vault-tokens:PASS")
    else
        test_results+=("vault-tokens:FAIL")
    fi
    
    # Test 3: Certificate validation
    log "Testing certificate validation..."
    if test_certificate_chain; then
        test_results+=("certificates:PASS")
    else
        test_results+=("certificates:FAIL")
    fi
    
    # Test 4: API authentication
    log "Testing API authentication..."
    if test_api_auth; then
        test_results+=("api-auth:PASS")
    else
        test_results+=("api-auth:FAIL")
    fi
    
    # Report results
    local passed=0
    local failed=0
    
    for result in "${test_results[@]}"; do
        local test_name=$(echo "$result" | cut -d: -f1)
        local test_status=$(echo "$result" | cut -d: -f2)
        
        if [[ "$test_status" == "PASS" ]]; then
            success "Auth test passed: $test_name"
            ((passed++))
        else
            warning "Auth test failed: $test_name"
            ((failed++))
        fi
    done
    
    log "Authentication test results: $passed passed, $failed failed"
    
    if [[ $failed -eq 0 ]]; then
        success "All authentication tests passed"
        return 0
    else
        warning "Some authentication tests failed"
        return 1
    fi
}

# Test service-to-service authentication
test_service_auth() {
    # Use korechain-api to test internal service calls
    local test_pod=$(kubectl get pods -n "$NAMESPACE" -l app=korechain-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$test_pod" ]]; then
        return 1
    fi
    
    # Test call to ULL API
    kubectl exec -n "$NAMESPACE" "$test_pod" -- curl -s -k --max-time 10 \
        "http://ull-api:8080/health" &> /dev/null
}

# Test Vault tokens
test_vault_tokens() {
    local vault_pod=$(kubectl get pods -n "$NAMESPACE" -l app=vault -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$vault_pod" ]]; then
        return 1
    fi
    
    # Test token lookup
    kubectl exec -n "$NAMESPACE" "$vault_pod" -- vault token lookup &> /dev/null
}

# Test certificate chain
test_certificate_chain() {
    # Check if all certificates are ready
    local certs=($(kubectl get certificates -n "$NAMESPACE" -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || echo ""))
    
    for cert in "${certs[@]}"; do
        local ready=$(kubectl get certificate "$cert" -n "$NAMESPACE" -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || echo "False")
        if [[ "$ready" != "True" ]]; then
            return 1
        fi
    done
    
    return 0
}

# Test API authentication
test_api_auth() {
    # Test if we can authenticate with API tokens
    local api_token=$(kubectl get secret api-tokens -n "$NAMESPACE" -o jsonpath='{.data.internal-api-token}' 2>/dev/null | base64 -d || echo "")
    
    if [[ -z "$api_token" ]]; then
        return 1
    fi
    
    # Test the token with KoreChain API
    local test_pod=$(kubectl get pods -n "$NAMESPACE" -l app=korechain-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$test_pod" ]]; then
        return 1
    fi
    
    kubectl exec -n "$NAMESPACE" "$test_pod" -- curl -s --max-time 10 \
        -H "Authorization: Bearer $api_token" \
        "http://localhost:8080/api/v1/auth/verify" &> /dev/null
}

# Log to KoreChain
log_to_korechain() {
    log "Logging authentication recovery to KoreChain..."
    
    local recovery_summary="{
        \"operation\": \"authentication_recovery\",
        \"timestamp\": \"$(date -u +"%Y-%m-%dT%H:%M:%SZ")\",
        \"namespace\": \"$NAMESPACE\",
        \"operator\": \"${USER:-unknown}\",
        \"backup_location\": \"$AUTH_BACKUP_DIR\",
        \"certificates_rotated\": $(jq -c '.certificates_renewed // []' "$RECOVERY_LOG" 2>/dev/null || echo '[]'),
        \"secrets_rotated\": $(jq -c '.secrets_rotated // []' "$RECOVERY_LOG" 2>/dev/null || echo '[]'),
        \"status\": \"completed\"
    }"
    
    if command -v kubectl &> /dev/null; then
        # Try to log via KoreChain API
        local korechain_pod=$(kubectl get pods -n "$NAMESPACE" -l app=korechain-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
        
        if [[ -n "$korechain_pod" ]]; then
            kubectl exec -n "$NAMESPACE" "$korechain_pod" -- curl -s -X POST \
                "http://localhost:8080/api/v1/audit/events" \
                -H "Content-Type: application/json" \
                -d "$recovery_summary" &> /dev/null && \
            success "Recovery logged to KoreChain" || \
            warning "Could not log to KoreChain"
        fi
    fi
}

# Generate recovery report
generate_recovery_report() {
    log "Generating authentication recovery report..."
    
    local report_file="/tmp/auth-recovery-report-$(date +%Y%m%d-%H%M%S).md"
    
    cat > "$report_file" <<EOF
# Authentication Recovery Report

**Date**: $(date -u +"%Y-%m-%d %H:%M:%S UTC")  
**Operator**: ${USER:-unknown}  
**Namespace**: $NAMESPACE  

## Recovery Summary

Authentication recovery completed using KIP remediation system.

### Services Processed
$(for service in "${!SERVICES[@]}"; do echo "- $service (${SERVICES[$service]})"; done)

### Certificates Renewed
$(jq -r '.certificates_renewed[]? // "None"' "$RECOVERY_LOG" 2>/dev/null | sed 's/^/- /' || echo "- None")

### Secrets Rotated
$(jq -r '.secrets_rotated[]? // "None"' "$RECOVERY_LOG" 2>/dev/null | sed 's/^/- /' || echo "- None")

### Authentication Tests
- Service-to-service: $(test_service_auth && echo "✅ PASS" || echo "❌ FAIL")
- Vault tokens: $(test_vault_tokens && echo "✅ PASS" || echo "❌ FAIL")
- Certificates: $(test_certificate_chain && echo "✅ PASS" || echo "❌ FAIL")
- API authentication: $(test_api_auth && echo "✅ PASS" || echo "❌ FAIL")

## Files and Locations

- **Backup Directory**: \`$AUTH_BACKUP_DIR\`
- **Recovery Log**: \`$RECOVERY_LOG\`
- **This Report**: \`$report_file\`

## Next Steps

1. **Verify Services**: Check that all services are responding correctly
2. **Test Applications**: Run end-to-end application tests
3. **Monitor Logs**: Watch for authentication errors in application logs
4. **Update Documentation**: Update any hardcoded credentials or certificates

## Cleanup

After verification, you can clean up the backup:
\`\`\`bash
rm -rf $AUTH_BACKUP_DIR
\`\`\`

---
*Generated by KIP Authentication Recovery System*
EOF

    success "Recovery report generated: $report_file"
}

# Main execution
main() {
    log "KIP Authentication Recovery starting..."
    
    # Create audit log
    create_audit_log
    
    # Check prerequisites
    if ! check_kubectl; then
        error "kubectl not available"
        exit 1
    fi
    
    # Check/create namespace
    check_namespace
    
    # Create backup
    create_backup
    
    # Update audit log phase
    update_audit_log "phase" "\"service_verification\""
    
    # Check service health
    local unhealthy_services=()
    for service in "${!SERVICES[@]}"; do
        if ! check_service_health "$service"; then
            unhealthy_services+=("$service")
        fi
    done
    
    if [[ ${#unhealthy_services[@]} -gt 0 ]]; then
        warning "Unhealthy services detected: ${unhealthy_services[*]}"
    fi
    
    # Update audit log phase
    update_audit_log "phase" "\"endpoint_verification\""
    
    # Verify authentication endpoints
    if ! verify_auth_endpoints; then
        warning "Some authentication endpoints failed verification"
    fi
    
    # Update audit log phase
    update_audit_log "phase" "\"credential_rotation\""
    
    # Rotate certificates
    rotate_certificates
    
    # Rotate secrets
    rotate_secrets
    
    # Update audit log phase
    update_audit_log "phase" "\"service_restart\""
    
    # Restart services
    restart_services
    
    # Update audit log phase
    update_audit_log "phase" "\"vault_integration\""
    
    # Verify Vault integration
    verify_vault_integration
    
    # Update audit log phase
    update_audit_log "phase" "\"testing\""
    
    # Test authentication flow
    if test_auth_flow; then
        success "Authentication flow tests passed"
    else
        warning "Some authentication tests failed"
    fi
    
    # Update audit log phase
    update_audit_log "phase" "\"completed\""
    update_audit_log "status" "\"completed\""
    
    # Log to KoreChain
    log_to_korechain
    
    # Generate report
    generate_recovery_report
    
    success "Authentication recovery completed!"
    log "Next steps:"
    log "  1. Verify all services are responding correctly"
    log "  2. Run end-to-end application tests"
    log "  3. Monitor logs for authentication errors"
    log "  4. Update any hardcoded credentials"
    log ""
    log "Backup available at: $AUTH_BACKUP_DIR"
    log "Recovery log: $RECOVERY_LOG"
}

# Execute main function
main "$@"