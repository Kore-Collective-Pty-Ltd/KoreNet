#!/bin/bash

# KIP Vaults Module - HashiCorp Vault Initialization Script
# This script initializes and configures Vault for the KorePay Infrastructure Platform

set -euo pipefail

# Configuration
VAULT_NAMESPACE="kip-system"
VAULT_SERVICE="vault"
VAULT_ADDR="https://vault.${VAULT_NAMESPACE}.svc.cluster.local:8200"
VAULT_INIT_FILE="/tmp/vault-init.json"
VAULT_UNSEAL_THRESHOLD=3
VAULT_UNSEAL_SHARES=5

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

success() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] ✓ $1${NC}"
}

warning() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] ⚠ $1${NC}"
}

error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ✗ $1${NC}"
}

# Check prerequisites
check_prerequisites() {
    log "Checking prerequisites..."
    
    if ! command -v kubectl &> /dev/null; then
        error "kubectl is not installed"
        exit 1
    fi
    
    if ! command -v vault &> /dev/null; then
        error "vault CLI is not installed"
        exit 1
    fi
    
    if ! kubectl get namespace ${VAULT_NAMESPACE} &> /dev/null; then
        log "Creating namespace ${VAULT_NAMESPACE}"
        kubectl create namespace ${VAULT_NAMESPACE}
    fi
    
    success "Prerequisites check completed"
}

# Deploy Vault
deploy_vault() {
    log "Deploying HashiCorp Vault..."
    
    # Apply Vault deployment
    kubectl apply -f vault-deployment.yaml
    
    # Wait for Vault pods to be running
    log "Waiting for Vault pods to be ready..."
    kubectl wait --for=condition=Ready pod -l app=vault -n ${VAULT_NAMESPACE} --timeout=300s
    
    success "Vault deployed successfully"
}

# Initialize Vault
initialize_vault() {
    log "Initializing Vault..."
    
    # Port forward to access Vault
    kubectl port-forward -n ${VAULT_NAMESPACE} svc/vault 8200:8200 &
    PORT_FORWARD_PID=$!
    sleep 5
    
    export VAULT_ADDR="https://localhost:8200"
    export VAULT_SKIP_VERIFY=true
    
    # Check if Vault is already initialized
    if vault status 2>/dev/null | grep -q "Initialized.*true"; then
        warning "Vault is already initialized"
        kill $PORT_FORWARD_PID
        return 0
    fi
    
    # Initialize Vault
    vault operator init \
        -key-shares=${VAULT_UNSEAL_SHARES} \
        -key-threshold=${VAULT_UNSEAL_THRESHOLD} \
        -format=json > ${VAULT_INIT_FILE}
    
    if [ ! -f ${VAULT_INIT_FILE} ]; then
        error "Failed to initialize Vault"
        kill $PORT_FORWARD_PID
        exit 1
    fi
    
    success "Vault initialized successfully"
    
    # Store unseal keys and root token in Kubernetes secrets
    UNSEAL_KEY_0=$(cat ${VAULT_INIT_FILE} | jq -r '.unseal_keys_b64[0]')
    UNSEAL_KEY_1=$(cat ${VAULT_INIT_FILE} | jq -r '.unseal_keys_b64[1]')
    UNSEAL_KEY_2=$(cat ${VAULT_INIT_FILE} | jq -r '.unseal_keys_b64[2]')
    ROOT_TOKEN=$(cat ${VAULT_INIT_FILE} | jq -r '.root_token')
    
    kubectl create secret generic vault-keys -n ${VAULT_NAMESPACE} \
        --from-literal=unseal-key-0=${UNSEAL_KEY_0} \
        --from-literal=unseal-key-1=${UNSEAL_KEY_1} \
        --from-literal=unseal-key-2=${UNSEAL_KEY_2} \
        --from-literal=root-token=${ROOT_TOKEN}
    
    # Unseal Vault
    vault operator unseal ${UNSEAL_KEY_0}
    vault operator unseal ${UNSEAL_KEY_1}
    vault operator unseal ${UNSEAL_KEY_2}
    
    kill $PORT_FORWARD_PID
    success "Vault unsealed successfully"
}

# Configure authentication methods
configure_auth() {
    log "Configuring authentication methods..."
    
    kubectl port-forward -n ${VAULT_NAMESPACE} svc/vault 8200:8200 &
    PORT_FORWARD_PID=$!
    sleep 5
    
    export VAULT_ADDR="https://localhost:8200"
    export VAULT_SKIP_VERIFY=true
    
    # Get root token
    ROOT_TOKEN=$(kubectl get secret vault-keys -n ${VAULT_NAMESPACE} -o jsonpath='{.data.root-token}' | base64 -d)
    export VAULT_TOKEN=${ROOT_TOKEN}
    
    # Enable Kubernetes auth method
    vault auth enable kubernetes
    
    # Configure Kubernetes auth
    vault write auth/kubernetes/config \
        token_reviewer_jwt="$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)" \
        kubernetes_host="https://$KUBERNETES_PORT_443_TCP_ADDR:443" \
        kubernetes_ca_cert=@/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
    
    # Enable JWT auth for external services
    vault auth enable jwt
    
    kill $PORT_FORWARD_PID
    success "Authentication methods configured"
}

# Configure secret engines
configure_engines() {
    log "Configuring secret engines..."
    
    kubectl port-forward -n ${VAULT_NAMESPACE} svc/vault 8200:8200 &
    PORT_FORWARD_PID=$!
    sleep 5
    
    export VAULT_ADDR="https://localhost:8200"
    export VAULT_SKIP_VERIFY=true
    
    ROOT_TOKEN=$(kubectl get secret vault-keys -n ${VAULT_NAMESPACE} -o jsonpath='{.data.root-token}' | base64 -d)
    export VAULT_TOKEN=${ROOT_TOKEN}
    
    # Enable KV secrets engine
    vault secrets enable -path=kv kv-v2
    
    # Enable PKI engine for root CA
    vault secrets enable -path=pki pki
    vault secrets tune -max-lease-ttl=87600h pki
    
    # Enable PKI engine for intermediate CA
    vault secrets enable -path=pki_int pki
    vault secrets tune -max-lease-ttl=43800h pki_int
    
    # Enable database secrets engine
    vault secrets enable database
    
    # Enable transit engine for encryption
    vault secrets enable transit
    
    # Create transit key for KorePay
    vault write -f transit/keys/korenet-master
    
    kill $PORT_FORWARD_PID
    success "Secret engines configured"
}

# Configure PKI
configure_pki() {
    log "Configuring PKI infrastructure..."
    
    kubectl port-forward -n ${VAULT_NAMESPACE} svc/vault 8200:8200 &
    PORT_FORWARD_PID=$!
    sleep 5
    
    export VAULT_ADDR="https://localhost:8200"
    export VAULT_SKIP_VERIFY=true
    
    ROOT_TOKEN=$(kubectl get secret vault-keys -n ${VAULT_NAMESPACE} -o jsonpath='{.data.root-token}' | base64 -d)
    export VAULT_TOKEN=${ROOT_TOKEN}
    
    # Generate root CA
    vault write -field=certificate pki/root/generate/internal \
        common_name="KorePay Root CA" \
        ttl=87600h > /tmp/ca.pem
    
    # Configure CA and CRL URLs
    vault write pki/config/urls \
        issuing_certificates="$VAULT_ADDR/v1/pki/ca" \
        crl_distribution_points="$VAULT_ADDR/v1/pki/crl"
    
    # Generate intermediate CA CSR
    vault write -field=csr pki_int/intermediate/generate/internal \
        common_name="KorePay Intermediate CA" \
        | tee /tmp/pki_intermediate.csr
    
    # Sign intermediate CA
    vault write -field=certificate pki/root/sign-intermediate \
        csr=@/tmp/pki_intermediate.csr \
        format=pem_bundle ttl="43800h" \
        | tee /tmp/intermediate.cert.pem
    
    # Set signed certificate
    vault write pki_int/intermediate/set-signed certificate=@/tmp/intermediate.cert.pem
    
    # Create role for service certificates
    vault write pki_int/roles/korenet-services \
        allowed_domains="kip-system.svc.cluster.local,korenet.local" \
        allow_subdomains=true \
        max_ttl="720h"
    
    kill $PORT_FORWARD_PID
    success "PKI infrastructure configured"
}

# Configure RBAC policies
configure_policies() {
    log "Configuring RBAC policies..."
    
    kubectl port-forward -n ${VAULT_NAMESPACE} svc/vault 8200:8200 &
    PORT_FORWARD_PID=$!
    sleep 5
    
    export VAULT_ADDR="https://localhost:8200"
    export VAULT_SKIP_VERIFY=true
    
    ROOT_TOKEN=$(kubectl get secret vault-keys -n ${VAULT_NAMESPACE} -o jsonpath='{.data.root-token}' | base64 -d)
    export VAULT_TOKEN=${ROOT_TOKEN}
    
    # Apply KIP policy
    vault policy write kip-policy vault-policy.hcl
    
    # Create Kubernetes auth roles
    vault write auth/kubernetes/role/korenet \
        bound_service_account_names=korenet \
        bound_service_account_namespaces=kip-system \
        policies=kip-policy \
        ttl=24h
    
    vault write auth/kubernetes/role/sentinel \
        bound_service_account_names=sentinel \
        bound_service_account_namespaces=kip-system \
        policies=kip-policy \
        ttl=24h
    
    vault write auth/kubernetes/role/ull \
        bound_service_account_names=ull \
        bound_service_account_namespaces=kip-system \
        policies=kip-policy \
        ttl=24h
    
    vault write auth/kubernetes/role/lick \
        bound_service_account_names=lick \
        bound_service_account_namespaces=kip-system \
        policies=kip-policy \
        ttl=24h
    
    kill $PORT_FORWARD_PID
    success "RBAC policies configured"
}

# Enable audit logging
configure_audit() {
    log "Configuring audit logging..."
    
    kubectl port-forward -n ${VAULT_NAMESPACE} svc/vault 8200:8200 &
    PORT_FORWARD_PID=$!
    sleep 5
    
    export VAULT_ADDR="https://localhost:8200"
    export VAULT_SKIP_VERIFY=true
    
    ROOT_TOKEN=$(kubectl get secret vault-keys -n ${VAULT_NAMESPACE} -o jsonpath='{.data.root-token}' | base64 -d)
    export VAULT_TOKEN=${ROOT_TOKEN}
    
    # Enable file audit backend
    vault audit enable file file_path=/vault/logs/audit.log
    
    kill $PORT_FORWARD_PID
    success "Audit logging configured"
}

# Health check
health_check() {
    log "Performing health check..."
    
    kubectl port-forward -n ${VAULT_NAMESPACE} svc/vault 8200:8200 &
    PORT_FORWARD_PID=$!
    sleep 5
    
    export VAULT_ADDR="https://localhost:8200"
    export VAULT_SKIP_VERIFY=true
    
    # Check Vault status
    if vault status; then
        success "Vault is healthy and unsealed"
    else
        error "Vault health check failed"
        kill $PORT_FORWARD_PID
        exit 1
    fi
    
    kill $PORT_FORWARD_PID
}

# Main execution
main() {
    log "Starting KIP Vaults module initialization..."
    
    check_prerequisites
    deploy_vault
    initialize_vault
    configure_auth
    configure_engines
    configure_pki
    configure_policies
    configure_audit
    health_check
    
    success "KIP Vaults module initialization completed successfully!"
    
    warning "IMPORTANT: Backup the vault initialization keys stored in:"
    warning "  - Kubernetes secret: vault-keys (namespace: ${VAULT_NAMESPACE})"
    warning "  - File: ${VAULT_INIT_FILE}"
    warning "Store these keys securely - they are required to unseal Vault!"
}

# Execute main function
main "$@"