#!/bin/bash
set -e


echo "======================================"
echo "Nostro Clearance Fix - South Africa"
echo "Version: 1.0.0"
echo "======================================"
echo ""

NAMESPACE="korenet"
VAULT_NAME="koreconfigsa"
RESOURCE_GROUP="korenetprod"
AKS_CLUSTER="akskoreneet"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "ℹ $1"
}

check_prerequisites() {
    print_info "Checking prerequisites..."
    
    if ! command -v kubectl &> /dev/null; then
        print_error "kubectl not found. Please install kubectl."
        exit 1
    fi
    print_success "kubectl found"
    
    if ! command -v az &> /dev/null; then
        print_error "Azure CLI not found. Please install Azure CLI."
        exit 1
    fi
    print_success "Azure CLI found"
    
    if ! az account show &> /dev/null; then
        print_error "Not logged into Azure. Please run: az login"
        exit 1
    fi
    print_success "Azure CLI authenticated"
    
    print_info "Configuring AKS access..."
    az aks get-credentials -g "$RESOURCE_GROUP" -n "$AKS_CLUSTER" --overwrite-existing
    print_success "AKS access configured"
    
    echo ""
}

create_namespace() {
    print_info "Creating namespace: $NAMESPACE"
    kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
    print_success "Namespace ready"
    echo ""
}

create_secrets() {
    print_info "Creating Kubernetes secrets from Azure Key Vault..."
    
    print_info "Creating nostro-secrets..."
    
    if ! az keyvault secret show --vault-name "$VAULT_NAME" --name NOSTRO-API-TOKEN &> /dev/null; then
        print_warning "NOSTRO-API-TOKEN not found in Key Vault. Using SENTINEL-BEARER as fallback."
        NOSTRO_TOKEN=$(az keyvault secret show --vault-name "$VAULT_NAME" --name SENTINEL-BEARER --query value -o tsv)
        az keyvault secret set --vault-name "$VAULT_NAME" --name NOSTRO-API-TOKEN --value "$NOSTRO_TOKEN" > /dev/null
    fi
    
    NOSTRO_API_TOKEN=$(az keyvault secret show --vault-name "$VAULT_NAME" --name NOSTRO-API-TOKEN --query value -o tsv)
    LICK_HMAC_KEY=$(az keyvault secret show --vault-name "$VAULT_NAME" --name KORE-LICK-HMAC-KEY --query value -o tsv)
    
    if ! az keyvault secret show --vault-name "$VAULT_NAME" --name NOSTRO-RECON-DB-URI &> /dev/null; then
        print_warning "NOSTRO-RECON-DB-URI not found. Creating placeholder..."
        DB_CONNECTION=$(az keyvault secret show --vault-name "$VAULT_NAME" --name FabricDb-ConnectionString --query value -o tsv 2>/dev/null || echo "")
        if [ -z "$DB_CONNECTION" ]; then
            print_error "No database connection string available. Please configure NOSTRO-RECON-DB-URI in Key Vault manually."
            exit 1
        fi
        az keyvault secret set --vault-name "$VAULT_NAME" --name NOSTRO-RECON-DB-URI --value "$DB_CONNECTION" > /dev/null
    fi
    
    RECON_DB_URI=$(az keyvault secret show --vault-name "$VAULT_NAME" --name NOSTRO-RECON-DB-URI --query value -o tsv)

    if ! az keyvault secret show --vault-name "$VAULT_NAME" --name TEAMS-WEBHOOK-NOSTRO &> /dev/null; then
        print_warning "TEAMS-WEBHOOK-NOSTRO not found in Key Vault. Teams alerts will log-only until it is set."
        TEAMS_WEBHOOK=""
    else
        TEAMS_WEBHOOK=$(az keyvault secret show --vault-name "$VAULT_NAME" --name TEAMS-WEBHOOK-NOSTRO --query value -o tsv)
    fi

    print_info "Resolving ARM_ENVELOPE (gated-action arming artefact)..."

    if az keyvault secret show --vault-name "$VAULT_NAME" --name NOSTRO-ARM-ENVELOPE &> /dev/null; then
        ARM_ENVELOPE=$(az keyvault secret show --vault-name "$VAULT_NAME" --name NOSTRO-ARM-ENVELOPE --query value -o tsv)
        print_success "Using existing NOSTRO-ARM-ENVELOPE from Key Vault"
    else
        print_warning "No NOSTRO-ARM-ENVELOPE in Key Vault."
        echo "  Arming gated actions (fx auto-release, SWIFT resend, force-settle)"
        echo "  requires the operator confirmation phrase: ARM NOSTRO-CLEARANCE-SA"
        read -r -p "  Type the confirmation phrase to mint an arm envelope, or Enter to skip (propose mode): " ARM_CONFIRM
        if [ "$ARM_CONFIRM" = "ARM NOSTRO-CLEARANCE-SA" ]; then
            ARM_ACTOR="${AZURE_CLIENT_NAME:-$(az account show --query user.name -o tsv 2>/dev/null || echo unknown)}"
            ARM_TS=$(date -u +%Y-%m-%dT%H:%M:%SZ)
            ARM_NONCE=$(openssl rand -hex 8)
            ARM_SIG=$(printf 'nostro-clearance-sa|%s|%s|%s' "$ARM_ACTOR" "$ARM_TS" "$ARM_NONCE" \
                | openssl dgst -sha256 -hmac "$LICK_HMAC_KEY" -hex | awk '{print $NF}')
            ARM_ENVELOPE="arm://nostro-clearance-sa/${ARM_ACTOR}/${ARM_TS}/${ARM_NONCE}/${ARM_SIG}"
            az keyvault secret set --vault-name "$VAULT_NAME" \
                --name NOSTRO-ARM-ENVELOPE --value "$ARM_ENVELOPE" > /dev/null
            print_success "Arm envelope minted and recorded in Key Vault (NOSTRO-ARM-ENVELOPE)"
        else
            ARM_ENVELOPE=""
            print_warning "No confirmation given - deploying WITHOUT arm envelope."
            print_warning "EXECUTION_MODE=armed in manifests will FAIL CLOSED (proposals only)."
        fi
    fi

    kubectl create secret generic nostro-secrets -n "$NAMESPACE" \
        --from-literal=recon-db-uri="$RECON_DB_URI" \
        --from-literal=nostro-api-token="$NOSTRO_API_TOKEN" \
        --from-literal=lick-hmac-key="$LICK_HMAC_KEY" \
        --from-literal=teams-webhook-url="$TEAMS_WEBHOOK" \
        --from-literal=arm-envelope="$ARM_ENVELOPE" \
        --dry-run=client -o yaml | kubectl apply -f -

    print_success "nostro-secrets created"

    print_info "Verifying korenet-secrets (EventBus / Service Bus)..."

    if ! kubectl get secret korenet-secrets -n "$NAMESPACE" &> /dev/null; then
        print_warning "korenet-secrets not found in $NAMESPACE. Attempting to create from Key Vault..."
        SB_CONN=$(az keyvault secret show --vault-name "$VAULT_NAME" --name AZURE-SERVICEBUS-CONNECTION-STRING --query value -o tsv 2>/dev/null \
            || az keyvault secret show --vault-name "$VAULT_NAME" --name SERVICEBUS-CONNECTION-STRING --query value -o tsv 2>/dev/null \
            || echo "")
        if [ -z "$SB_CONN" ]; then
            print_error "No Service Bus connection string in Key Vault (AZURE-SERVICEBUS-CONNECTION-STRING)."
            print_error "EventBus error routing will fail closed until korenet-secrets exists."
        else
            kubectl create secret generic korenet-secrets -n "$NAMESPACE" \
                --from-literal=azure-servicebus-connection-string="$SB_CONN" \
                --dry-run=client -o yaml | kubectl apply -f -
            print_success "korenet-secrets created"
        fi
    else
        print_success "korenet-secrets already exists"
    fi
    
    print_info "Creating kafka-secrets..."
    
    if ! az keyvault secret show --vault-name "$VAULT_NAME" --name KAFKA-BOOTSTRAP-SERVERS &> /dev/null; then
        print_warning "KAFKA-BOOTSTRAP-SERVERS not found. Creating placeholder..."
        az keyvault secret set --vault-name "$VAULT_NAME" --name KAFKA-BOOTSTRAP-SERVERS --value "kafka.korenet.cloud:9092" > /dev/null
    fi
    
    if ! az keyvault secret show --vault-name "$VAULT_NAME" --name KAFKA-SASL-USERNAME &> /dev/null; then
        print_warning "KAFKA-SASL-USERNAME not found. Creating placeholder..."
        az keyvault secret set --vault-name "$VAULT_NAME" --name KAFKA-SASL-USERNAME --value "nostro-fx-monitor" > /dev/null
    fi
    
    if ! az keyvault secret show --vault-name "$VAULT_NAME" --name KAFKA-SASL-PASSWORD &> /dev/null; then
        print_warning "KAFKA-SASL-PASSWORD not found. Creating secure password..."
        KAFKA_PASSWORD=$(openssl rand -base64 32)
        az keyvault secret set --vault-name "$VAULT_NAME" --name KAFKA-SASL-PASSWORD --value "$KAFKA_PASSWORD" > /dev/null
    fi
    
    KAFKA_BOOTSTRAP=$(az keyvault secret show --vault-name "$VAULT_NAME" --name KAFKA-BOOTSTRAP-SERVERS --query value -o tsv)
    KAFKA_USERNAME=$(az keyvault secret show --vault-name "$VAULT_NAME" --name KAFKA-SASL-USERNAME --query value -o tsv)
    KAFKA_PASSWORD=$(az keyvault secret show --vault-name "$VAULT_NAME" --name KAFKA-SASL-PASSWORD --query value -o tsv)
    
    kubectl create secret generic kafka-secrets -n "$NAMESPACE" \
        --from-literal=bootstrap-servers="$KAFKA_BOOTSTRAP" \
        --from-literal=sasl-username="$KAFKA_USERNAME" \
        --from-literal=sasl-password="$KAFKA_PASSWORD" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    print_success "kafka-secrets created"
    
    if ! kubectl get secret acr-credentials -n "$NAMESPACE" &> /dev/null; then
        print_warning "acr-credentials not found in namespace. Creating from default namespace..."
        if kubectl get secret acr-credentials -n default &> /dev/null; then
            kubectl get secret acr-credentials -n default -o yaml | \
                sed "s/namespace: default/namespace: $NAMESPACE/" | \
                kubectl apply -f -
            print_success "acr-credentials copied to $NAMESPACE"
        else
            print_error "acr-credentials not found. Please create ACR credentials secret."
            exit 1
        fi
    else
        print_success "acr-credentials already exists"
    fi
    
    echo ""
}

deploy_cronjobs() {
    print_info "Deploying CronJobs..."
    
    print_info "Deploying nostro-reconcile-za..."
    kubectl apply -f k8s/nostro-reconcile-cronjob.yaml
    print_success "nostro-reconcile-za deployed"
    
    print_info "Deploying fx-auto-release-za..."
    kubectl apply -f k8s/fx-auto-release-cronjob.yaml
    print_success "fx-auto-release-za deployed"
    
    print_info "Deploying nostro-stuck-retry..."
    kubectl apply -f k8s/stuck-retry-job.yaml
    print_success "nostro-stuck-retry deployed"
    
    echo ""
}

verify_deployment() {
    print_info "Verifying deployment..."
    
    echo ""
    print_info "CronJobs:"
    kubectl get cronjobs -n "$NAMESPACE" -l app=nostro-clearance
    
    echo ""
    print_info "Secrets:"
    kubectl get secrets -n "$NAMESPACE" | grep -E "nostro-secrets|kafka-secrets|acr-credentials"
    
    echo ""
    print_success "Deployment verification complete"
}

show_next_steps() {
    echo ""
    echo "======================================"
    echo "Deployment Complete!"
    echo "======================================"
    echo ""
    print_info "Next Steps:"
    echo ""
    echo "1. Monitor the reconciliation job logs:"
    echo "   kubectl logs -f -n $NAMESPACE -l component=reconciliation"
    echo ""
    echo "2. Monitor the FX monitor job logs:"
    echo "   kubectl logs -f -n $NAMESPACE -l component=fx-monitor"
    echo ""
    echo "3. Check CronJob schedules:"
    echo "   kubectl get cronjobs -n $NAMESPACE -l app=nostro-clearance"
    echo ""
    echo "4. Trigger a manual reconciliation job:"
    echo "   kubectl create job -n $NAMESPACE --from=cronjob/nostro-reconcile-za manual-recon-\$(date +%s)"
    echo ""
    echo "5. View all nostro clearance resources:"
    echo "   kubectl get all -n $NAMESPACE -l app=nostro-clearance"
    echo ""
    print_warning "CronJobs are deployed SUSPENDED (arm != launch)."
    echo "   To go live, unsuspend them:"
    echo "   kubectl patch cronjob nostro-reconcile-za -n $NAMESPACE -p '{\"spec\":{\"suspend\":false}}'"
    echo "   kubectl patch cronjob fx-auto-release-za -n $NAMESPACE -p '{\"spec\":{\"suspend\":false}}'"
    echo "   kubectl patch cronjob nostro-stuck-retry -n $NAMESPACE -p '{\"spec\":{\"suspend\":false}}'"
    echo ""
    print_warning "Important: Update the following secrets in Azure Key Vault if needed:"
    echo "   - KAFKA-BOOTSTRAP-SERVERS (currently placeholder)"
    echo "   - Database credentials for nostro_recon_za database"
    echo "   - SWIFT route credentials (SWIFT-*-API-KEY)"
    echo ""
}

main() {
    check_prerequisites
    create_namespace
    create_secrets
    deploy_cronjobs
    verify_deployment
    show_next_steps
}

main
