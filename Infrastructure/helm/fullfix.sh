#!/bin/bash
#

set -euo pipefail

RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
AKS_CLUSTER="${AKS_CLUSTER:-akskoreneet}"
NAMESPACE="${NAMESPACE:-korenet}"
SUBSCRIPTION_ID="${SUBSCRIPTION_ID:-5ebb02ce-71f3-409b-91d3-e33bd7352b03}"

SERVICE_ENDPOINT="${SERVICE_ENDPOINT:-https://api.korenet.cloud}"
# Managed services only — no in-cluster Postgres/Redis/RabbitMQ fallbacks.
# Defaults reflect the production Azure managed endpoints. Secrets/keys are
# resolved at runtime from Azure Key Vault `koreconfigsa`.
DB_ENDPOINT="${DB_ENDPOINT:-Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;User Id=korenet_admin;Encrypt=True;TrustServerCertificate=False}"
REDIS_ENDPOINT="${REDIS_ENDPOINT:-korenet-redis.redis.cache.windows.net:6380}"
SERVICEBUS_ENDPOINT="${SERVICEBUS_ENDPOINT:-korenet-servicebus-premium.servicebus.windows.net}"
# Legacy RabbitMQ endpoint retained only so older callers don't break; the
# secret/connection strings now always come from Azure Service Bus.
RABBITMQ_ENDPOINT="${RABBITMQ_ENDPOINT:-${SERVICEBUS_ENDPOINT}:5671}"

LOG_FILE="${LOG_FILE:-./fullfix.log}"
MAX_RETRIES="${MAX_RETRIES:-5}"
RETRY_INTERVAL="${RETRY_INTERVAL:-15}"
PARALLEL_WORKERS="${PARALLEL_WORKERS:-10}"

AZURE_KEYVAULT="${AZURE_KEYVAULT:-koreconfigsa}"
TLS_SECRET_NAME="${TLS_SECRET_NAME:-wildcardcloudcert}"
WILDCARD_CLOUD_CERT="${WILDCARD_CLOUD_CERT:-wildcardcloudcert}"

ALERT_WEBHOOK_URL="${ALERT_WEBHOOK_URL:-}"

CRITICAL_SERVICES=(
    "korehq"
    "quest"
    "one.korenet"
    "korenow"
    "hummingbird"
    "korenation"
    "koreguard"
    "watchdog"
    "koredoctor"
    "sentinel"
    "apikoremesh"
    "globalmesh"
    "quantum-handshake"
)

SERVICE_ENDPOINTS=(
    "https://api.korenet.cloud/health"
    "https://command.korenet.cloud/health"
    "https://admin.korenet.cloud/health"
    "https://koretreasury.korenet.cloud/health"
    "https://vault.korenet.cloud/health"
    "https://settlement.korenet.cloud/health"
    "https://monitor.korenet.cloud/health"
    "https://watchdog.korenet.cloud/health"
    "https://doctor.korenet.cloud/health"
    "https://control.korenet.cloud/health"
    "https://sentinel.korenet.cloud/api/health"
    "https://sentinelapi.korenet.cloud/health"
    "https://globalmesh.korenet.cloud/health"
    "https://korenow.korenet.cloud/health"
    "https://quest.korenet.cloud/health"
    "https://pulse.korenet.cloud/health"
    "https://ids.korenet.cloud/health"
    "https://values.korenet.cloud/health"
    "https://openbanking.korenet.cloud/health"
    "https://lick.korenet.cloud/health"
)

BLOCKCHAIN_ENDPOINTS=(
    "https://btc-validator.korenet.cloud/rpc"
    "https://eth-validator.korenet.cloud/rpc"
    "https://tron-validator.korenet.cloud/rpc"
    "https://polygon-validator.korenet.cloud/rpc"
    "https://bsc-validator.korenet.cloud/rpc"
    "https://avalanche-validator.korenet.cloud/rpc"
    "https://arbitrum-validator.korenet.cloud/rpc"
    "https://sol-validator.korenet.cloud/rpc"
)

log() {
    local level="${2:-INFO}"
    echo "$(date '+%Y-%m-%d %H:%M:%S') [$level] $1" | tee -a "$LOG_FILE"
}

log_error() {
    log "$1" "ERROR"
}

log_success() {
    log "$1" "SUCCESS"
}

log_warning() {
    log "$1" "WARNING"
}

send_alert() {
    local msg=$1
    log_error "$msg"
    if [ -n "$ALERT_WEBHOOK_URL" ]; then
        PAYLOAD=$(jq -n --arg text "[KoreNet FULLFIX ALERT] $msg" '{
          "type": "message",
          "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard", "version": "1.4",
            "body": [
              {"type": "TextBlock", "text": "KoreNet FULLFIX ALERT", "weight": "Bolder", "size": "Medium", "color": "attention"},
              {"type": "TextBlock", "text": $text, "wrap": true, "color": "attention"}
            ]
          }}]
        }') || PAYLOAD="{\"type\":\"message\",\"attachments\":[{\"contentType\":\"application/vnd.microsoft.card.adaptive\",\"content\":{\"type\":\"AdaptiveCard\",\"version\":\"1.4\",\"body\":[{\"type\":\"TextBlock\",\"text\":\"[KoreNet FULLFIX ALERT] ${msg}\"}]}}]}"
        curl -X POST -H 'Content-Type: application/json' --data "${PAYLOAD}" "$ALERT_WEBHOOK_URL" >/dev/null 2>&1 || true
    fi
}

check_dependencies() {
    log "Checking required dependencies..."

    local missing_deps=()

    for cmd in kubectl helm az curl sqlcmd redis-cli jq; do
        if ! command -v "$cmd" &> /dev/null; then
            missing_deps+=("$cmd")
        fi
    done

    if [ ${#missing_deps[@]} -gt 0 ]; then
        log_error "Missing dependencies: ${missing_deps[*]}"
        log "Attempting to install missing dependencies..."

        for dep in "${missing_deps[@]}"; do
            case "$dep" in
                sqlcmd)
                    # sqlcmd (go-sqlcmd / mssql-tools) is optional — the DB
                    # check falls back to a TCP probe when it is absent.
                    log_warning "sqlcmd not installed; Azure SQL check will use a TCP probe instead"
                    ;;
                redis-cli)
                    sudo apt-get update && sudo apt-get install -y redis-tools || true
                    ;;
                jq)
                    sudo apt-get update && sudo apt-get install -y jq || true
                    ;;
                *)
                    log_warning "Cannot auto-install $dep, please install manually"
                    ;;
            esac
        done
    else
        log_success "All dependencies available"
    fi
}

authenticate_azure() {
    log "Authenticating with Azure..."

    if [ -n "${AZURE_CLIENT_ID:-}" ] && [ -n "${AZURE_CLIENT_SECRET:-}" ] && [ -n "${AZURE_TENANT_ID:-}" ]; then
        az login --service-principal \
            -u "$AZURE_CLIENT_ID" \
            -p "$AZURE_CLIENT_SECRET" \
            --tenant "$AZURE_TENANT_ID" 2>&1 | tee -a "$LOG_FILE" || {
            log_warning "Service principal authentication failed, trying interactive"
            az login 2>&1 | tee -a "$LOG_FILE"
        }
    else
        log "Using existing Azure authentication"
    fi

    az account set --subscription "$SUBSCRIPTION_ID" 2>&1 | tee -a "$LOG_FILE"
    az aks get-credentials \
        --resource-group "$RESOURCE_GROUP" \
        --name "$AKS_CLUSTER" \
        --overwrite-existing 2>&1 | tee -a "$LOG_FILE"

    log_success "Azure authentication complete"
}

check_endpoint() {
    local url=$1
    local name="${2:-$url}"
    local timeout="${3:-10}"

    if curl -k -s -f --connect-timeout "$timeout" --max-time 30 "$url" > /dev/null 2>&1; then
        log_success "✅ Endpoint reachable: $name"
        return 0
    else
        log_error "❌ Endpoint unreachable: $name ($url)"
        return 1
    fi
}

check_all_endpoints() {
    log "Checking all service endpoints..."

    local failed_endpoints=()
    local endpoint_pids=()

    for endpoint in "${SERVICE_ENDPOINTS[@]}"; do
        (
            if ! check_endpoint "$endpoint" "$endpoint" 15; then
                echo "$endpoint" >> /tmp/fullfix_failed_endpoints.txt
            fi
        ) &
        endpoint_pids+=($!)

        if [ ${#endpoint_pids[@]} -ge $PARALLEL_WORKERS ]; then
            for pid in "${endpoint_pids[@]}"; do
                wait "$pid" || true
            done
            endpoint_pids=()
        fi
    done

    for pid in "${endpoint_pids[@]}"; do
        wait "$pid" || true
    done

    if [ -f /tmp/fullfix_failed_endpoints.txt ]; then
        mapfile -t failed_endpoints < /tmp/fullfix_failed_endpoints.txt
        rm -f /tmp/fullfix_failed_endpoints.txt

        if [ ${#failed_endpoints[@]} -gt 0 ]; then
            log_warning "Failed endpoints: ${#failed_endpoints[@]}"
            for ep in "${failed_endpoints[@]}"; do
                log_error "  - $ep"
            done
            return 1
        fi
    fi

    log_success "All service endpoints healthy"
    return 0
}

# conn_get "<ado-connection-string>" key [key...] — print the value of the
# first matching key (case-insensitive, surrounding whitespace trimmed).
conn_get() {
    local conn="$1"; shift
    local want pair k v
    local -a pairs
    IFS=';' read -ra pairs <<< "$conn"
    for want in "$@"; do
        want="$(printf '%s' "$want" | tr '[:upper:]' '[:lower:]')"
        for pair in "${pairs[@]}"; do
            k="$(printf '%s' "${pair%%=*}" | tr '[:upper:]' '[:lower:]' | sed 's/^ *//;s/ *$//')"
            v="$(printf '%s' "${pair#*=}" | sed 's/^ *//;s/ *$//')"
            if [ "$k" = "$want" ]; then
                printf '%s' "$v"
                return 0
            fi
        done
    done
    return 0
}

check_database() {
    log "Checking Azure SQL connectivity (managed service only)..."

    # DB_ENDPOINT is an ADO.NET SQL Server connection string, e.g.
    # Server=tcp:<server>.database.windows.net,1433;Database=<db>;User Id=<user>
    local db_server db_host db_port db_name db_user
    db_server="$(conn_get "$DB_ENDPOINT" "Server" "Data Source" "Address" "Addr")"
    db_server="${db_server#tcp:}"
    db_host="${db_server%%,*}"
    db_port=""
    if [ "$db_server" != "$db_host" ]; then db_port="${db_server#*,}"; fi
    if [ -z "$db_port" ]; then db_port="1433"; fi
    db_name="$(conn_get "$DB_ENDPOINT" "Database" "Initial Catalog")"
    db_user="$(conn_get "$DB_ENDPOINT" "User Id" "UID" "User")"

    if [ -z "$db_host" ]; then
        log_error "❌ DB_ENDPOINT has no Server/Data Source — cannot check Azure SQL"
        return 1
    fi

    # Authenticated check: sqlcmd (go-sqlcmd / mssql-tools18) + DATABASE_PASSWORD.
    # SQLCMDPASSWORD keeps the password off the command line.
    if command -v sqlcmd >/dev/null 2>&1 && [ -n "${DATABASE_PASSWORD:-}" ]; then
        if SQLCMDPASSWORD="$DATABASE_PASSWORD" sqlcmd -S "tcp:${db_host},${db_port}" -d "$db_name" -U "$db_user" -l 15 -b -Q "SELECT 1" >/dev/null 2>&1; then
            log_success "✅ Database reachable (Azure SQL, authenticated)"
            return 0
        fi
        log_error "❌ Database unreachable (Azure SQL authenticated check failed)"
        return 1
    fi

    # Fallback: TCP reachability probe only (no credentials available).
    if timeout 10 bash -c "exec 3<>/dev/tcp/${db_host}/${db_port}" >/dev/null 2>&1; then
        log_warning "⚠️  Azure SQL endpoint ${db_host}:${db_port} reachable (TCP only — set DATABASE_PASSWORD and install sqlcmd for an authenticated check)"
        return 0
    fi

    log_error "❌ Database unreachable"
    return 1
}

check_redis() {
    log "Checking Azure Cache for Redis connectivity (managed service only)..."

    local redis_host="${REDIS_ENDPOINT%%:*}"
    local redis_port="${REDIS_ENDPOINT##*:}"
    if [ "$redis_host" = "$redis_port" ] || [ -z "$redis_port" ]; then redis_port="6380"; fi

    # NEVER probe an in-cluster Redis pod — Azure Cache for Redis is the only
    # supported Redis surface in production. A `kubectl exec` into a `redis` pod
    # is treated as a configuration regression and refused.
    if kubectl get pod -n "$NAMESPACE" -l app=redis >/dev/null 2>&1 && \
       [ "$(kubectl get pod -n "$NAMESPACE" -l app=redis -o name 2>/dev/null | wc -l)" -gt 0 ]; then
        log_error "❌ In-cluster Redis pod detected in namespace $NAMESPACE — KoreNet requires Azure Cache for Redis as the only Redis surface. Delete the in-cluster Deployment before retrying."
        return 2
    fi

    local redis_password="${REDIS_PASSWORD:-}"
    if [ -z "$redis_password" ] && command -v az >/dev/null 2>&1; then
        redis_password="$(az keyvault secret show --vault-name "$AZURE_KEYVAULT" --name redis-password --query value -o tsv 2>/dev/null || true)"
    fi

    if [ -z "$redis_password" ]; then
        log_warning "⚠️  Redis password not available (set REDIS_PASSWORD or grant Key Vault access). Skipping live PING."
        return 0
    fi

    if command -v redis-cli >/dev/null 2>&1; then
        if redis-cli -h "$redis_host" -p "$redis_port" -a "$redis_password" --tls --no-auth-warning ping 2>/dev/null | grep -q PONG; then
            log_success "✅ Azure Cache for Redis reachable: ${redis_host}:${redis_port}"
            return 0
        fi
        log_error "❌ Azure Cache for Redis PING failed against ${redis_host}:${redis_port}"
        return 1
    fi

    log_warning "⚠️  redis-cli not installed; cannot verify Azure Cache for Redis from this host."
    return 0
}

check_rabbitmq() {
    log "Checking RabbitMQ connectivity..."

    local rabbitmq_host=$(echo "$RABBITMQ_ENDPOINT" | cut -d: -f1)
    local rabbitmq_port=$(echo "$RABBITMQ_ENDPOINT" | cut -d: -f2)

    if [ -z "$rabbitmq_port" ]; then rabbitmq_port="5672"; fi

    if kubectl get pod -n "$NAMESPACE" -l app=rabbitmq >/dev/null 2>&1; then
        local rabbitmq_pod=$(kubectl get pod -n "$NAMESPACE" -l app=rabbitmq -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)

        if [ -n "$rabbitmq_pod" ]; then
            if kubectl exec -n "$NAMESPACE" "$rabbitmq_pod" -- rabbitmqctl status >/dev/null 2>&1; then
                log_success "✅ RabbitMQ reachable"
                return 0
            fi
        fi
    fi

    log_warning "❌ RabbitMQ check skipped or unreachable"
    return 1
}

check_pod_health() {
    log "Checking Kubernetes pod health..."

    if ! kubectl get namespace "$NAMESPACE" >/dev/null 2>&1; then
        log_error "Namespace $NAMESPACE does not exist"
        return 1
    fi

    local total_pods=$(kubectl get pods -n "$NAMESPACE" --no-headers 2>/dev/null | wc -l)
    local running_pods=$(kubectl get pods -n "$NAMESPACE" --field-selector=status.phase=Running --no-headers 2>/dev/null | wc -l)
    local failed_pods=$(kubectl get pods -n "$NAMESPACE" --field-selector=status.phase!=Running,status.phase!=Succeeded --no-headers 2>/dev/null | wc -l)

    log "Pod status: $running_pods/$total_pods running, $failed_pods failed"

    if [ "$failed_pods" -gt 0 ]; then
        log_warning "Failed pods detected:"
        kubectl get pods -n "$NAMESPACE" --field-selector=status.phase!=Running,status.phase!=Succeeded 2>&1 | tee -a "$LOG_FILE"
        return 1
    fi

    log_success "✅ All pods healthy"
    return 0
}

check_tls_certificates() {
    log "Checking TLS certificates..."

    if ! kubectl get secret "$TLS_SECRET_NAME" -n "$NAMESPACE" >/dev/null 2>&1; then
        log_error "❌ TLS secret $TLS_SECRET_NAME not found"
        return 1
    fi

    log_success "✅ TLS certificates present"
    return 0
}

restart_failed_pods() {
    log "Restarting failed pods..."

    local failed_pods=$(kubectl get pods -n "$NAMESPACE" --field-selector=status.phase!=Running,status.phase!=Succeeded -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || echo "")

    if [ -z "$failed_pods" ]; then
        log "No failed pods to restart"
        return 0
    fi

    for pod in $failed_pods; do
        log "Restarting pod: $pod"
        kubectl delete pod "$pod" -n "$NAMESPACE" --ignore-not-found=true
    done

    log_success "Failed pods restarted, waiting for recovery..."
    sleep 30
}

create_missing_secrets() {
    log "Creating missing secrets..."

    if ! kubectl get secret korenet-secrets -n "$NAMESPACE" >/dev/null 2>&1; then
        log "Creating korenet-secrets from Azure Key Vault $AZURE_KEYVAULT..."

        # Resolve managed-service connection strings/keys from Azure Key Vault.
        # No placeholders are accepted; if a value cannot be fetched the script
        # aborts so production secrets are never stamped with a stub.
        local kv_redis kv_redis_conn kv_servicebus kv_sql kv_jwt kv_paylockx
        kv_redis="$(az keyvault secret show --vault-name "$AZURE_KEYVAULT" --name redis-password --query value -o tsv 2>/dev/null || true)"
        kv_redis_conn="$(az keyvault secret show --vault-name "$AZURE_KEYVAULT" --name Redis-ConnectionString --query value -o tsv 2>/dev/null || true)"
        kv_servicebus="$(az keyvault secret show --vault-name "$AZURE_KEYVAULT" --name ServiceBus-ConnectionString --query value -o tsv 2>/dev/null || true)"
        # Azure SQL (PostgreSQL retired): canonical SQL Server connection string.
        kv_sql="$(az keyvault secret show --vault-name "$AZURE_KEYVAULT" --name korenet-sql-connection-string --query value -o tsv 2>/dev/null || true)"
        kv_jwt="$(az keyvault secret show --vault-name "$AZURE_KEYVAULT" --name SUPERADMIN-JWT-TOKEN --query value -o tsv 2>/dev/null || true)"
        kv_paylockx="$(az keyvault secret show --vault-name "$AZURE_KEYVAULT" --name PAYLOCKX-API-KEY --query value -o tsv 2>/dev/null || true)"

        for var in kv_redis kv_redis_conn kv_servicebus kv_sql; do
            if [ -z "${!var}" ]; then
                log_error "❌ Required Key Vault secret missing for $var — refusing to create korenet-secrets with placeholder values."
                return 1
            fi
        done

        kubectl create secret generic korenet-secrets \
            --from-literal=DATABASE_CONNECTION_STRING="${DATABASE_CONNECTION_STRING:-$kv_sql}" \
            --from-literal=sql-connection-string="${kv_sql}" \
            --from-literal=JWT_SECRET_KEY="${JWT_SECRET_KEY:-$kv_jwt}" \
            --from-literal=jwt-secret="${JWT_SECRET_KEY:-$kv_jwt}" \
            --from-literal=ENCRYPTION_KEY="${ENCRYPTION_KEY:?ENCRYPTION_KEY env var required (W26 — no hardcoded default)}" \
            --from-literal=PAYLOCKX_API_KEY="${PAYLOCKX_API_KEY:-$kv_paylockx}" \
            --from-literal=ConnectionStrings__ServiceBus="${kv_servicebus}" \
            --from-literal=servicebus-connection-string="${kv_servicebus}" \
            --from-literal=REDIS_PASSWORD="${kv_redis}" \
            --from-literal=redis-connection-string="${kv_redis_conn}" \
            -n "$NAMESPACE" \
            --dry-run=client -o yaml | kubectl apply -f -

        log_success "korenet-secrets created from Azure Key Vault (managed services only)"
    else
        log "korenet-secrets already exists"
    fi
}

create_tls_from_keyvault() {
    log "Creating TLS certificates from Azure Key Vault..."

    if az keyvault secret show --vault-name "$AZURE_KEYVAULT" --name "$WILDCARD_CLOUD_CERT" >/dev/null 2>&1; then
        local cert_value=$(az keyvault secret show --vault-name "$AZURE_KEYVAULT" --name "$WILDCARD_CLOUD_CERT" --query value -o tsv)

        echo "$cert_value" | base64 -d > /tmp/tls.pfx

        openssl pkcs12 -in /tmp/tls.pfx -nocerts -nodes -out /tmp/tls.key -passin pass:"${TLS_PFX_PASSWORD:-}" 2>/dev/null || true
        openssl pkcs12 -in /tmp/tls.pfx -clcerts -nokeys -out /tmp/tls.crt -passin pass:"${TLS_PFX_PASSWORD:-}" 2>/dev/null || true

        if [ -f /tmp/tls.key ] && [ -f /tmp/tls.crt ]; then
            kubectl create secret tls "$TLS_SECRET_NAME" \
                --key=/tmp/tls.key \
                --cert=/tmp/tls.crt \
                -n "$NAMESPACE" \
                --dry-run=client -o yaml | kubectl apply -f -

            log_success "TLS secret created from Key Vault"
        else
            log_error "Failed to extract certificate and key from PFX"
        fi

        rm -f /tmp/tls.pfx /tmp/tls.key /tmp/tls.crt
    else
        log_warning "Certificate not found in Key Vault"
    fi
}

scale_cluster_if_needed() {
    log "Checking cluster capacity..."

    local node_count=$(kubectl get nodes --no-headers 2>/dev/null | wc -l)
    local min_nodes=10

    if [ "$node_count" -lt "$min_nodes" ]; then
        log_warning "Cluster has only $node_count nodes, scaling to $min_nodes..."

        az aks scale \
            --resource-group "$RESOURCE_GROUP" \
            --name "$AKS_CLUSTER" \
            --node-count "$min_nodes" \
            --nodepool-name mainpool 2>&1 | tee -a "$LOG_FILE"

        log_success "Cluster scaled to $min_nodes nodes"
        sleep 60
    else
        log "Cluster has sufficient capacity: $node_count nodes"
    fi
}

check_blockchain_endpoints() {
    log "Checking blockchain validator endpoints..."

    local failed_count=0

    for endpoint in "${BLOCKCHAIN_ENDPOINTS[@]}"; do
        if ! check_endpoint "$endpoint" "$endpoint" 10; then
            ((failed_count++)) || true
        fi
    done

    if [ "$failed_count" -gt 0 ]; then
        log_warning "$failed_count blockchain endpoints unreachable"
        return 1
    fi

    log_success "✅ All blockchain endpoints healthy"
    return 0
}

validate_critical_services() {
    log "Validating critical KoreNet services..."

    local missing_services=()

    for service in "${CRITICAL_SERVICES[@]}"; do
        if ! kubectl get deployment -n "$NAMESPACE" -l app="$service" >/dev/null 2>&1; then
            if ! kubectl get pod -n "$NAMESPACE" -l app="$service" >/dev/null 2>&1; then
                missing_services+=("$service")
            fi
        fi
    done

    if [ ${#missing_services[@]} -gt 0 ]; then
        log_error "Missing critical services: ${missing_services[*]}"
        return 1
    fi

    log_success "✅ All critical services deployed"
    return 0
}

run_full_validation() {
    log "=========================================="
    log "KoreNet Full-Fix Validation Starting"
    log "=========================================="

    local validation_status=0

    if ! check_database; then
        log_warning "Database connectivity issue detected"
        validation_status=1
    fi

    check_redis || true
    check_rabbitmq || true

    if ! check_pod_health; then
        log_warning "Pod health issues detected"
        validation_status=1
    fi

    if ! check_tls_certificates; then
        log_warning "TLS certificate issues detected"
        validation_status=1
    fi

    if ! validate_critical_services; then
        log_warning "Critical services missing"
        validation_status=1
    fi

    if ! check_all_endpoints; then
        log_warning "Service endpoint issues detected"
        validation_status=1
    fi

    check_blockchain_endpoints || true

    log "=========================================="
    if [ $validation_status -eq 0 ]; then
        log_success "✅ Full validation PASSED"
    else
        log_warning "⚠️  Full validation completed with warnings"
    fi
    log "=========================================="

    return $validation_status
}

run_auto_fix() {
    log "=========================================="
    log "KoreNet Auto-Fix Starting"
    log "=========================================="

    kubectl get namespace "$NAMESPACE" >/dev/null 2>&1 || kubectl create namespace "$NAMESPACE"

    scale_cluster_if_needed

    create_missing_secrets

    if ! check_tls_certificates; then
        create_tls_from_keyvault
    fi

    restart_failed_pods

    log "Waiting for services to stabilize..."
    sleep 30

    kubectl wait --for=condition=available --timeout=300s deployment --all -n "$NAMESPACE" 2>&1 | tee -a "$LOG_FILE" || {
        log_warning "Some deployments not ready within timeout"
    }

    log "=========================================="
    log_success "✅ Auto-fix completed"
    log "=========================================="
}

main() {
    log "=========================================="
    log "KoreNet Full-Fix Script v7.7.7"
    log "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')"
    log "=========================================="

    check_dependencies

    authenticate_azure

    VALIDATION_EXIT_CODE=0
    run_full_validation || VALIDATION_EXIT_CODE=$?

    if [ $VALIDATION_EXIT_CODE -ne 0 ]; then
        log "Validation detected issues, running auto-fix..."
        run_auto_fix

        log "Re-validating after auto-fix..."
        FINAL_EXIT_CODE=0
        run_full_validation || FINAL_EXIT_CODE=$?

        if [ $FINAL_EXIT_CODE -eq 0 ]; then
            log_success "✅ Issues resolved successfully"
        else
            log_error "❌ Some issues remain after auto-fix"
            send_alert "KoreNet infrastructure has persistent issues after auto-fix"
        fi

        exit $FINAL_EXIT_CODE
    else
        log_success "✅ All systems operational"
        exit 0
    fi
}

trap 'log "Script interrupted"; exit 130' SIGINT SIGTERM

main "$@"
