#!/bin/bash
# KoreNet PostgreSQL Migration Rollback Script
# Rolls back from Azure PostgreSQL to Kubernetes PostgreSQL
# Version: 1.0.0

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="${SCRIPT_DIR}/rollback-$(date +%Y%m%d-%H%M%S).log"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() {
    local message="$@"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo -e "${timestamp} ${message}" | tee -a "${LOG_FILE}"
}

log_info() { log "${message}"; }
log_warn() { log "${YELLOW}WARNING: $@${NC}"; }
log_error() { log "${RED}ERROR: $@${NC}"; }
log_success() { log "${GREEN}SUCCESS: $@${NC}"; }

# Rollback triggers
check_rollback_triggers() {
    log "Checking rollback triggers..."
    
    TRIGGERS_MET=false
    
    # Check if Azure PostgreSQL is unreachable
    if ! PGPASSWORD="$AZURE_PASSWORD" psql -h "$AZURE_HOST" -p 5432 -U "$AZURE_USER" -d "$AZURE_DB" -c "SELECT 1;" > /dev/null 2>&1; then
        log_warn "Azure PostgreSQL is unreachable"
        TRIGGERS_MET=true
    fi
    
    # Check error rate threshold (would need monitoring integration)
    # This is a placeholder for actual monitoring check
    
    # Check latency threshold
    START_TIME=$(date +%s%N)
    PGPASSWORD="$AZURE_PASSWORD" psql -h "$AZURE_HOST" -p 5432 -U "$AZURE_USER" -d "$AZURE_DB" -c "SELECT 1;" > /dev/null 2>&1 || true
    END_TIME=$(date +%s%N)
    LATENCY=$(( (END_TIME - START_TIME) / 1000000 ))
    
    if [ $LATENCY -gt 5000 ]; then
        log_warn "Azure PostgreSQL latency exceeds 5000ms: ${LATENCY}ms"
        TRIGGERS_MET=true
    fi
    
    if [ "$TRIGGERS_MET" = true ]; then
        log_warn "Rollback triggers detected"
        return 0
    else
        log "No rollback triggers detected"
        return 1
    fi
}

# Revert Kubernetes secrets
revert_kubernetes_secrets() {
    log "Reverting Kubernetes secrets..."
    
    # Original Kubernetes PostgreSQL connection string
    K8S_CONNECTION_STRING="Host=postgres.korenet.svc.cluster.local;Database=korenet_fabric;Username=korenet;Password=${K8S_PASSWORD};SSL Mode=Prefer;Pooling=true;Minimum Pool Size=5;Maximum Pool Size=100"
    
    # Update secret in korenet namespace
    kubectl create secret generic fabric-db-connection \
        --from-literal=connection-string="$K8S_CONNECTION_STRING" \
        --namespace=korenet \
        --dry-run=client -o yaml | kubectl apply -f -
    
    # Update secret in default namespace
    kubectl create secret generic fabric-db-connection \
        --from-literal=connection-string="$K8S_CONNECTION_STRING" \
        --namespace=default \
        --dry-run=client -o yaml | kubectl apply -f -
    
    log_success "Kubernetes secrets reverted"
}

# Revert Azure Key Vault
revert_azure_keyvault() {
    log "Reverting Azure Key Vault secrets..."
    
    K8S_CONNECTION_STRING="Host=postgres.korenet.svc.cluster.local;Database=korenet_fabric;Username=korenet;Password=${K8S_PASSWORD};SSL Mode=Prefer;Pooling=true;Minimum Pool Size=5;Maximum Pool Size=100"
    
    az keyvault secret set \
        --vault-name koreconfigsa \
        --name FABRIC-DB-CONNECTION-STRING \
        --value "$K8S_CONNECTION_STRING" \
        --output none
    
    log_success "Azure Key Vault secrets reverted"
}

# Restart dependent services
restart_services() {
    log "Restarting dependent services..."
    
    SERVICES=(
        "fabric-data"
        "korenet-api"
        "treasury"
        "koresettlement"
        "korevault-master"
    )
    
    for service in "${SERVICES[@]}"; do
        log "Restarting $service..."
        kubectl rollout restart deployment/$service -n korenet 2>/dev/null || \
        kubectl rollout restart deployment/$service -n default 2>/dev/null || \
        log_warn "Could not restart $service"
    done
    
    log_success "Services restart initiated"
}

# Verify rollback
verify_rollback() {
    log "Verifying rollback..."
    
    # Wait for services to restart
    sleep 30
    
    # Check Kubernetes PostgreSQL connectivity
    kubectl run pg-test --rm -i --restart=Never --image=postgres:16 -- \
        psql "host=postgres.korenet.svc.cluster.local dbname=korenet_fabric user=korenet password=${K8S_PASSWORD}" \
        -c "SELECT 1;" > /dev/null 2>&1
    
    if [ $? -eq 0 ]; then
        log_success "Kubernetes PostgreSQL connectivity verified"
    else
        log_error "Kubernetes PostgreSQL connectivity failed"
        return 1
    fi
    
    # Check service health
    for service in fabric-data korenet-api; do
        READY=$(kubectl get deployment $service -n korenet -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo "0")
        if [ "$READY" -gt 0 ]; then
            log_success "$service is ready ($READY replicas)"
        else
            log_warn "$service may not be ready"
        fi
    done
    
    log_success "Rollback verification complete"
}

# Send notifications
send_notifications() {
    log "Sending rollback notifications..."
    
    # Teams notification
    TEAMS_WEBHOOK="${TEAMS_WEBHOOK:-https://hooks.teams.com/triggers/T09BN1H6D37/9401233304756/5e1b67c692b1b445f2cbfc3ba1036977}"
    
    curl -X POST "$TEAMS_WEBHOOK" \
        -H "Content-Type: application/json" \
        -d "{
            \"text\": \"KoreNet PostgreSQL Migration Rollback Executed\",
            \"blocks\": [
                {
                    \"type\": \"section\",
                    \"text\": {
                        \"type\": \"mrkdwn\",
                        \"text\": \"*KoreNet PostgreSQL Migration Rollback*\n\nRollback from Azure PostgreSQL to Kubernetes PostgreSQL has been executed.\n\n*Time:* $(date)\n*Reason:* Manual rollback or trigger threshold exceeded\"
                    }
                }
            ]
        }" 2>/dev/null || log_warn "Could not send Teams notification"
    
    log_success "Notifications sent"
}

# Generate rollback report
generate_report() {
    REPORT_FILE="${SCRIPT_DIR}/rollback-report-$(date +%Y%m%d-%H%M%S).md"
    
    cat > "$REPORT_FILE" << EOF
# KoreNet PostgreSQL Migration Rollback Report

**Executed:** $(date)
**Operator:** ${USER:-unknown}

## Actions Taken

1. Reverted Kubernetes secrets to point to Kubernetes PostgreSQL
2. Updated Azure Key Vault connection string
3. Restarted dependent services
4. Verified connectivity to Kubernetes PostgreSQL

## Service Status

$(kubectl get deployments -n korenet -o wide 2>/dev/null || echo "Could not retrieve deployment status")

## Next Steps

1. Investigate root cause of migration failure
2. Review Azure PostgreSQL logs
3. Check application error logs
4. Plan remediation before retry

## Contacts

- Platform Team: platform@korenet.cloud
- On-Call: oncall@korenet.cloud

EOF

    log_success "Rollback report saved to: $REPORT_FILE"
}

# Main
main() {
    log "=== KoreNet PostgreSQL Migration Rollback ==="
    
    # Configuration
    AZURE_HOST="${AZURE_HOST:-psql-korenet-fabric.postgres.database.azure.com}"
    AZURE_DB="${AZURE_DB:-korenet_fabric}"
    AZURE_USER="${AZURE_USER:-korenet_admin}"
    AZURE_PASSWORD="${AZURE_PASSWORD:-}"
    K8S_PASSWORD="${K8S_PASSWORD:-}"
    
    # Load passwords from Azure Key Vault if not set
    if [ -z "$AZURE_PASSWORD" ]; then
        AZURE_PASSWORD=$(az keyvault secret show --vault-name koreconfigsa --name azure-postgresql-admin-password --query value -o tsv 2>/dev/null || echo "")
    fi
    
    if [ -z "$K8S_PASSWORD" ]; then
        K8S_PASSWORD=$(az keyvault secret show --vault-name koreconfigsa --name postgresql-password --query value -o tsv 2>/dev/null || echo "")
    fi
    
    if [ -z "$K8S_PASSWORD" ]; then
        log_error "Kubernetes PostgreSQL password not available"
        exit 1
    fi
    
    # Confirm rollback
    if [ "${FORCE_ROLLBACK:-false}" != "true" ]; then
        read -p "Are you sure you want to rollback to Kubernetes PostgreSQL? (yes/no): " CONFIRM
        if [ "$CONFIRM" != "yes" ]; then
            log "Rollback cancelled"
            exit 0
        fi
    fi
    
    # Execute rollback
    revert_kubernetes_secrets
    revert_azure_keyvault
    restart_services
    verify_rollback
    send_notifications
    generate_report
    
    log_success "=== Rollback Complete ==="
}

main "$@"
