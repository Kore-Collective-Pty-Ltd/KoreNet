#!/bin/bash

set -euo pipefail

RESOURCE_GROUP="korenetprod"
AKS_CLUSTER="akskoreneet"
NAMESPACE="korenet"
HELM_CHART_PATH="./Infrastructure/helm/korenet-umbrella"
VALUES_FILE="$HELM_CHART_PATH/values.yaml"
PROD_VALUES_FILE="./Infrastructure/helm/prod-values-akskoreneet.yaml"
TLS_SECRET_NAME="korenet-api-tls"
PAYLOCKX_TLS_SECRET="paylockx-monitor-tls"
SUBSCRIPTION_ID="5ebb02ce-71f3-409b-91d3-e33bd7352b03"

AZURE_KEYVAULT="koreconfigsa"
WILDCARD_CLOUD_CERT="wildcardcloudcert"
WILDCARD_VIP_CERT="wildcardvipcert"

MAX_RETRIES=5
RETRY_INTERVAL=15       # seconds between retries
MONITOR_INTERVAL=300    # 5 minutes between monitoring cycles

ALERT_WEBHOOK_URL="${ALERT_WEBHOOK_URL:-}"

MODULES=(
    "korenet-api"
    "treasury"
    "koreid"
    "korevalues"
    "lick"
    "korepulse"
    "stablecoin"
    "controlcenter"
    "common-fabric"
    "fabric-data"
    "koredoctor"
    "paylockx-monitor"
    "watchdog"
    "doctor"
    "explorer"
    "korebridge"
    "korerouter"
    "koreoracle"
    "governance"
    "compliance"
    "security"
    "quest"
    "keymanager"
    "unify"
    "korehq"
    "docs"
    "charts"
    ""
    "smartcontract"
    "mesh"
    "globalmeshDashboard"
    "isdo"
    "flashloan"
    "flashmint"
)

SERVICES=(
    "api.korenet.cloud"
    "command.korenet.cloud"
    "koretreasury.korenet.cloud"
    "watchdog.korenet.cloud"
    "doctor.korenet.cloud"
    "vault.korenet.cloud"
    "settlement.korenet.cloud"
    "monitor.korenet.cloud"
    "admin.korenet.cloud"
    "control.korenet.cloud"
    "openbanking.korenet.cloud"
    "lick.korenet.cloud"
    "pulse.korenet.cloud"
    "ids.korenet.cloud"
    "values.korenet.cloud"
)

BLOCKCHAIN_ENDPOINTS=(
    "https://btc-validator.korenet.cloud/rpc"
    "https://eth-validator.korenet.cloud/rpc"
    "https://tron-validator.korenet.cloud/rpc"
    "https://polygon-validator.korenet.cloud/rpc"
    "https://bsc-validator.korenet.cloud/rpc"
    "https://avalanche-validator.korenet.cloud/rpc"
    "https://arbitrum-validator.korenet.cloud/rpc"
)

PAYLOCKX_API="https://app-lpbqwbwd.fly.dev/health"

LOG_FILE="./korenet_monitor.log"

log_msg() {
    local msg=$1
    echo "$(date '+%Y-%m-%d %H:%M:%S') $msg" | tee -a $LOG_FILE
}

send_alert() {
    local msg=$1
    log_msg "[ALERT] $msg"
    if [ -n "$ALERT_WEBHOOK_URL" ]; then
        curl -X POST -H 'Content-type: application/json' \
             --data "{\"text\":\"[KoreNet ALERT] $msg\"}" $ALERT_WEBHOOK_URL >/dev/null 2>&1 || true
    fi
}

retry_until_success() {
    local name=$1
    local cmd=$2
    local attempt=1
    while [ $attempt -le $MAX_RETRIES ]; do
        if eval "$cmd"; then
            log_msg "[SUCCESS] $name reachable"
            return 0
        else
            log_msg "[WARNING] $name unreachable, retry $attempt/$MAX_RETRIES"
            attempt=$((attempt+1))
            sleep $RETRY_INTERVAL
        fi
    done
    send_alert "$name failed after $MAX_RETRIES attempts"
    return 1
}

restart_failed_pods() {
    local FAILED_PODS=$(kubectl get pods -n $NAMESPACE --field-selector=status.phase!=Running -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || echo "")
    if [ -n "$FAILED_PODS" ]; then
        for pod in $FAILED_PODS; do
            log_msg "[INFO] Restarting failed pod $pod"
            kubectl delete pod $pod -n $NAMESPACE --ignore-not-found=true
        done
    else
        log_msg "[INFO] No failed pods found"
    fi
}

check_tls_certificates() {
    log_msg "[INFO] Checking TLS certificate status"

    if ! kubectl get secret $TLS_SECRET_NAME -n $NAMESPACE >/dev/null 2>&1; then
        log_msg "[WARNING] TLS secret $TLS_SECRET_NAME not found, attempting to create from Azure Key Vault"
        create_tls_from_keyvault
    fi

    if ! kubectl get secret $PAYLOCKX_TLS_SECRET -n $NAMESPACE >/dev/null 2>&1; then
        log_msg "[WARNING] TLS secret $PAYLOCKX_TLS_SECRET not found, attempting to create from Azure Key Vault"
        create_tls_from_keyvault
    fi
}

create_tls_from_keyvault() {
    log_msg "[INFO] Creating TLS secrets from Azure Key Vault"

    local SCRIPT_PATH="./Scripts/create-tls-secrets-from-keyvault.sh"
    if [ -f "$SCRIPT_PATH" ]; then
        bash "$SCRIPT_PATH" "$AZURE_KEYVAULT" "$WILDCARD_CLOUD_CERT" "$WILDCARD_VIP_CERT" "${TLS_PFX_PASSWORD:-}" "$NAMESPACE" "$TLS_SECRET_NAME" "$PAYLOCKX_TLS_SECRET" || {
            log_msg "[WARNING] Failed to create TLS secrets from Key Vault"
        }
    else
        log_msg "[WARNING] TLS creation script not found at $SCRIPT_PATH"
    fi
}

create_korenet_secrets() {
    log_msg "[INFO] Creating/updating korenet-secrets from Azure Key Vault (managed services only)"

    local KEYVAULT="${AZURE_KEYVAULT:-koreconfigsa}"

    # Resolve every secret from Key Vault. No placeholder fallbacks are
    # permitted — production must never run with a stub Redis/Postgres/SB key.
    local kv_postgres kv_redis_conn kv_redis_pw kv_servicebus kv_jwt kv_paylockx kv_cc kv_mon
    kv_postgres="$(az keyvault secret show --vault-name "$KEYVAULT" --name FabricDb-ConnectionString --query value -o tsv 2>/dev/null || true)"
    kv_redis_conn="$(az keyvault secret show --vault-name "$KEYVAULT" --name Redis-ConnectionString --query value -o tsv 2>/dev/null || true)"
    kv_redis_pw="$(az keyvault secret show --vault-name "$KEYVAULT" --name redis-password --query value -o tsv 2>/dev/null || true)"
    kv_servicebus="$(az keyvault secret show --vault-name "$KEYVAULT" --name ServiceBus-ConnectionString --query value -o tsv 2>/dev/null || true)"
    kv_jwt="$(az keyvault secret show --vault-name "$KEYVAULT" --name SUPERADMIN-JWT-TOKEN --query value -o tsv 2>/dev/null || true)"
    kv_paylockx="$(az keyvault secret show --vault-name "$KEYVAULT" --name PAYLOCKX-API-KEY --query value -o tsv 2>/dev/null || true)"
    kv_cc="$(az keyvault secret show --vault-name "$KEYVAULT" --name CONTROLCENTER-AUTH-TOKEN --query value -o tsv 2>/dev/null || true)"
    kv_mon="$(az keyvault secret show --vault-name "$KEYVAULT" --name MONITORING-API-KEY --query value -o tsv 2>/dev/null || true)"

    for required in kv_postgres kv_redis_conn kv_redis_pw kv_servicebus; do
        if [ -z "${!required}" ]; then
            log_msg "[ERROR] Required Key Vault secret missing for $required — refusing to write placeholder values into korenet-secrets."
            return 1
        fi
    done

    local DATABASE_CONNECTION_STRING="${DATABASE_CONNECTION_STRING:-$kv_postgres}"
    local JWT_SECRET_KEY="${JWT_SECRET_KEY:-$kv_jwt}"
    local ENCRYPTION_KEY="${ENCRYPTION_KEY:-}"
    if [ -z "$ENCRYPTION_KEY" ]; then
        log_msg "[ERROR] ENCRYPTION_KEY env var or Key Vault value required (W26 — no hardcoded default)"
        return 1
    fi
    local PAYLOCKX_API_KEY="${PAYLOCKX_API_KEY:-$kv_paylockx}"
    local REDIS_PASSWORD="${REDIS_PASSWORD:-$kv_redis_pw}"
    local REDIS_CONNECTION_STRING="${REDIS_CONNECTION_STRING:-$kv_redis_conn}"
    local SERVICEBUS_CONNECTION_STRING="${SERVICEBUS_CONNECTION_STRING:-$kv_servicebus}"
    local POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-$(printf '%s' "$kv_postgres" | sed -n 's/.*Password=\([^;]*\).*/\1/p')}"
    local CONTROLCENTER_AUTH_TOKEN="${CONTROLCENTER_AUTH_TOKEN:-$kv_cc}"
    local MONITORING_API_KEY="${MONITORING_API_KEY:-$kv_mon}"

    kubectl create secret generic korenet-secrets \
        --from-literal=DATABASE_CONNECTION_STRING="$DATABASE_CONNECTION_STRING" \
        --from-literal=postgres-connection-string="$DATABASE_CONNECTION_STRING" \
        --from-literal=JWT_SECRET_KEY="$JWT_SECRET_KEY" \
        --from-literal=jwt-secret="$JWT_SECRET_KEY" \
        --from-literal=ENCRYPTION_KEY="$ENCRYPTION_KEY" \
        --from-literal=PAYLOCKX_API_KEY="$PAYLOCKX_API_KEY" \
        --from-literal=ConnectionStrings__ServiceBus="$SERVICEBUS_CONNECTION_STRING" \
        --from-literal=servicebus-connection-string="$SERVICEBUS_CONNECTION_STRING" \
        --from-literal=REDIS_PASSWORD="$REDIS_PASSWORD" \
        --from-literal=redis-connection-string="$REDIS_CONNECTION_STRING" \
        --from-literal=POSTGRES_PASSWORD="$POSTGRES_PASSWORD" \
        --from-literal=CONTROLCENTER_AUTH_TOKEN="$CONTROLCENTER_AUTH_TOKEN" \
        --from-literal=MONITORING_API_KEY="$MONITORING_API_KEY" \
        -n "$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -
}

deploy_umbrella_chart() {
    log_msg "[INFO] Deploying KoreNet umbrella chart with production configuration"

    cd "$HELM_CHART_PATH"
    helm dependency update
    cd - >/dev/null

    helm upgrade --install korenet "$HELM_CHART_PATH" \
        -n "$NAMESPACE" \
        --create-namespace \
        -f "$VALUES_FILE" \
        -f "$PROD_VALUES_FILE" \
        --set global.environment="production" \
        --set bitcoin-node.enabled=true \
        --set monitoring.enabled=true \
        --set globalmeshDashboard.enabled=true \
        --wait \
        --timeout 15m
}

validate_deployment_health() {
    log_msg "[INFO] Validating deployment health"

    kubectl wait --for=condition=available --timeout=300s deployment --all -n "$NAMESPACE" || {
        log_msg "[WARNING] Some deployments not ready within timeout"
    }

    local FAILED_PODS=$(kubectl get pods -n "$NAMESPACE" --field-selector=status.phase!=Running -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || echo "")
    if [ -n "$FAILED_PODS" ]; then
        send_alert "Failed pods detected: $FAILED_PODS"
    fi
}

authenticate_azure() {
    log_msg "[INFO] Authenticating with Azure"

    if [ -n "${AZURE_CLIENT_ID:-}" ] && [ -n "${AZURE_CLIENT_SECRET:-}" ] && [ -n "${AZURE_TENANT_ID:-}" ]; then
        az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" --tenant "$AZURE_TENANT_ID" || {
            log_msg "[WARNING] Service principal authentication failed, falling back to interactive login"
            az login
        }
    else
        log_msg "[INFO] Service principal credentials not found, using interactive login"
        az login
    fi

    az account set --subscription "$SUBSCRIPTION_ID"
    az aks get-credentials --resource-group "$RESOURCE_GROUP" --name "$AKS_CLUSTER" --overwrite-existing
}

main_monitoring_loop() {
    while true; do
        log_msg "==================== KoreNet Production Monitoring Cycle Start ===================="

        kubectl get namespace "$NAMESPACE" >/dev/null 2>&1 || kubectl create namespace "$NAMESPACE"

        check_tls_certificates

        create_korenet_secrets

        deploy_umbrella_chart

        restart_failed_pods

        validate_deployment_health

        for svc in "${SERVICES[@]}"; do
            retry_until_success "$svc" "curl -k --connect-timeout 10 --max-time 30 https://$svc/health >/dev/null 2>&1"
        done

        for rpc in "${BLOCKCHAIN_ENDPOINTS[@]}"; do
            retry_until_success "$rpc" "curl -k --connect-timeout 10 --max-time 30 $rpc >/dev/null 2>&1"
        done

        retry_until_success "PayLockX API" "curl -k --connect-timeout 10 --max-time 30 $PAYLOCKX_API >/dev/null 2>&1"

        log_msg "[INFO] Validating network connectivity to core services"
        for svc in api.korenet.cloud koretreasury.korenet.cloud vault.korenet.cloud; do
            retry_until_success "$svc DNS" "nslookup $svc >/dev/null 2>&1"
        done

        log_msg "[INFO] Current deployment status:"
        kubectl get pods -n "$NAMESPACE" -o wide | tee -a "$LOG_FILE"

        log_msg "==================== KoreNet Production Monitoring Cycle Complete ===================="
        log_msg "[INFO] Sleeping $MONITOR_INTERVAL seconds until next cycle..."
        sleep $MONITOR_INTERVAL
    done
}

main() {
    log_msg "[INFO] Starting KoreNet 24/7 Autonomous Production Monitoring"
    log_msg "[INFO] Target: AKS cluster $AKS_CLUSTER in resource group $RESOURCE_GROUP"
    log_msg "[INFO] Namespace: $NAMESPACE"
    log_msg "[INFO] Production mode: ALL modules enabled, real blockchain operations"

    if ! command -v kubectl &> /dev/null; then
        log_msg "[ERROR] kubectl is not installed or not in PATH"
        exit 1
    fi

    if ! command -v helm &> /dev/null; then
        log_msg "[ERROR] Helm is not installed or not in PATH"
        exit 1
    fi

    if ! command -v az &> /dev/null; then
        log_msg "[ERROR] Azure CLI is not installed or not in PATH"
        exit 1
    fi

    authenticate_azure

    main_monitoring_loop
}

trap 'log_msg "[INFO] KoreNet monitoring script terminated"; exit 0' SIGTERM SIGINT

main "$@"
