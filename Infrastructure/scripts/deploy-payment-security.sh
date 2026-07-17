#!/bin/bash
set -euo pipefail


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
K8S_DIR="${SCRIPT_DIR}/../kubernetes"
NAMESPACE="${KORENET_NAMESPACE:-korenet}"

log_info() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] INFO: $*"
}

log_error() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $*"
    exit 1
}

log_success() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] SUCCESS: $*"
}

check_prerequisites() {
    log_info "Checking prerequisites..."
    
    if ! command -v kubectl &> /dev/null; then
        log_error "kubectl not found. Please install kubectl."
    fi
    
    if ! command -v cosign &> /dev/null; then
        log_error "cosign not found. Please install cosign."
    fi
    
    if ! kubectl cluster-info &> /dev/null; then
        log_error "Cannot connect to Kubernetes cluster. Please check kubeconfig."
    fi
    
    log_success "Prerequisites check passed"
}

create_namespace() {
    log_info "Ensuring namespace $NAMESPACE exists..."
    
    if ! kubectl get namespace "$NAMESPACE" &> /dev/null; then
        kubectl create namespace "$NAMESPACE"
        log_success "Created namespace $NAMESPACE"
    else
        log_info "Namespace $NAMESPACE already exists"
    fi
}

deploy_audit_policy() {
    log_info "Deploying Kubernetes audit policy..."
    
    if [ -f "${K8S_DIR}/payment-audit-policy.yaml" ]; then
        log_info "Note: Audit policy requires cluster admin privileges and API server restart"
        log_info "Audit policy file created at: ${K8S_DIR}/payment-audit-policy.yaml"
        log_info "Manual steps required:"
        echo "  1. Copy audit policy to control plane: /etc/kubernetes/audit-policy.yaml"
        echo "  2. Update kube-apiserver manifest with:"
        echo "     --audit-policy-file=/etc/kubernetes/audit-policy.yaml"
        echo "     --audit-log-path=/var/log/kubernetes/audit.log"
        echo "     --audit-log-maxage=30"
        echo "     --audit-log-maxbackup=10"
        echo "     --audit-log-maxsize=100"
        log_success "Audit policy file prepared"
    else
        log_error "Audit policy file not found"
    fi
}

deploy_integrity_monitor() {
    log_info "Deploying payment integrity monitor..."
    
    if [ -f "${K8S_DIR}/payment-integrity-cronjob.yaml" ]; then
        kubectl apply -f "${K8S_DIR}/payment-integrity-cronjob.yaml"
        log_success "Payment integrity monitor deployed"
        
        kubectl wait --for=condition=Complete --timeout=30s \
            -n "$NAMESPACE" configmap/payment-integrity-script 2>/dev/null || true
    else
        log_error "Payment integrity CronJob manifest not found"
    fi
}

deploy_security_locks() {
    log_info "Deploying security lock job..."
    
    if [ -f "${K8S_DIR}/payment-security-lock-job.yaml" ]; then
        kubectl apply -f "${K8S_DIR}/payment-security-lock-job.yaml"
        log_success "Security lock job deployed"
        
        log_info "Waiting for security lock job to complete..."
        kubectl wait --for=condition=Complete --timeout=120s \
            -n "$NAMESPACE" job/payment-security-lock-init 2>/dev/null || {
            log_info "Job still running, checking logs..."
            kubectl logs -n "$NAMESPACE" job/payment-security-lock-init --tail=20 || true
        }
    else
        log_error "Security lock job manifest not found"
    fi
}

sign_container_images() {
    log_info "Signing container images with cosign..."
    
    if [ -z "${AZURE_CLIENT_ID:-}" ] || [ -z "${AZURE_CLIENT_SECRET:-}" ]; then
        log_info "Azure credentials not set. Skipping image signing."
        log_info "To sign images, export AZURE_CLIENT_ID and AZURE_CLIENT_SECRET"
        return 0
    fi
    
    ACR_NAME="${ACR_NAME:-korenetsacr}"
    ACR_REGISTRY="${ACR_NAME}.azurecr.io"
    
    log_info "Logging into ACR: $ACR_REGISTRY"
    echo "$AZURE_CLIENT_SECRET" | docker login "$ACR_REGISTRY" \
        -u "$AZURE_CLIENT_ID" --password-stdin || {
        log_info "ACR login failed, continuing without image signing"
        return 0
    }
    
    IMAGE_TAG="${KORENET_VERSION:-4.5.2}"
    API_IMAGE="${ACR_REGISTRY}/api:${IMAGE_TAG}"
    
    log_info "Signing image: $API_IMAGE"
    
    if [ ! -f "$HOME/.cosign/cosign.key" ]; then
        log_info "Generating cosign key pair..."
        mkdir -p "$HOME/.cosign"
        COSIGN_PASSWORD="" cosign generate-key-pair --output-key-prefix "$HOME/.cosign/cosign"
        log_success "Cosign key pair generated"
    fi
    
    COSIGN_PASSWORD="" cosign sign --key "$HOME/.cosign/cosign.key" "$API_IMAGE" --yes || {
        log_info "Image signing failed (image may not exist yet)"
        return 0
    }
    
    log_success "Container image signed: $API_IMAGE"
    
    log_info "Verifying signature..."
    cosign verify --key "$HOME/.cosign/cosign.pub" "$API_IMAGE" || {
        log_error "Image signature verification failed"
    }
    
    log_success "Image signature verified"
}

verify_deployment() {
    log_info "Verifying security deployment..."
    
    if kubectl get cronjob -n "$NAMESPACE" payment-integrity-monitor &> /dev/null; then
        log_success "✓ Payment integrity monitor CronJob deployed"
    else
        log_error "✗ Payment integrity monitor CronJob not found"
    fi
    
    if kubectl get job -n "$NAMESPACE" payment-security-lock-init &> /dev/null; then
        log_success "✓ Security lock job deployed"
    else
        log_error "✗ Security lock job not found"
    fi
    
    if kubectl get serviceaccount -n "$NAMESPACE" payment-integrity-sa &> /dev/null; then
        log_success "✓ Payment integrity service account created"
    else
        log_error "✗ Payment integrity service account not found"
    fi
    
    if kubectl get serviceaccount -n "$NAMESPACE" payment-security-sa &> /dev/null; then
        log_success "✓ Payment security service account created"
    else
        log_error "✗ Payment security service account not found"
    fi
    
    log_success "Security deployment verification complete"
}

print_summary() {
    cat << EOF

================================================================================
Payment Security Deployment Summary
================================================================================

Deployed Components:
  ✓ Payment Integrity Monitor (CronJob - runs every 10 minutes)
  ✓ Security Lock Job (One-time initialization)
  ✓ RBAC Policies (ServiceAccounts, Roles, RoleBindings)
  ✓ Audit Policy (requires manual API server configuration)

Container Image Signing:
  • Cosign installed and configured
  • Key pair location: ~/.cosign/
  • Use: cosign sign --key ~/.cosign/cosign.key <image>
  • Verify: cosign verify --key ~/.cosign/cosign.pub <image>

Next Steps:
  1. Configure API server audit policy (see deployment logs)
  2. Sign all KoreNet container images before deployment
  3. Monitor CronJob execution: kubectl logs -n $NAMESPACE cronjob/payment-integrity-monitor
  4. Check security locks: kubectl describe namespace $NAMESPACE

For audit logs (once configured):
  kubectl logs -n $NAMESPACE -l component=security

================================================================================
EOF
}

main() {
    log_info "Starting payment security deployment for KoreNet"
    
    check_prerequisites
    create_namespace
    deploy_audit_policy
    deploy_integrity_monitor
    deploy_security_locks
    sign_container_images
    verify_deployment
    print_summary
    
    log_success "Payment security deployment completed successfully"
}

main "$@"
