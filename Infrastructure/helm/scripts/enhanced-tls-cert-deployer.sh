#!/usr/bin/env bash
set -euo pipefail

AZURE_TENANT_ID="${AZURE_TENANT_ID:-c44685be-fd01-4433-a3b6-c46d3e11b82c}"
AZURE_CLIENT_ID="${AZURE_CLIENT_ID:-ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288}"
# Fail-closed: client secret must be supplied via env (Key Vault / CI secret
# store). A previously hardcoded value was removed and MUST be rotated in Entra.
AZURE_CLIENT_SECRET="${AZURE_CLIENT_SECRET:?AZURE_CLIENT_SECRET is required (source from Key Vault; do not hardcode)}"
NAMESPACE="korenet"
KEYVAULT_NAME="${KEYVAULT_NAME:-korenet-kv}"

usage() {
    echo "Usage: $0 [options]"
    echo "Options:"
    echo "  --namespace, -n NAMESPACE    Kubernetes namespace (default: korenet)"
    echo "  --keyvault, -k VAULT_NAME    Azure Key Vault name (default: korenet-kv)"
    echo "  --tenant-id TENANT_ID        Azure tenant ID"
    echo "  --client-id CLIENT_ID        Azure client ID"
    echo "  --client-secret SECRET       Azure client secret"
    echo "  --dry-run                    Show what would be done without making changes"
    echo "  --help, -h                   Show this help message"
    exit 1
}

DRY_RUN=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --namespace|-n)
            NAMESPACE="$2"; shift 2 ;;
        --keyvault|-k)
            KEYVAULT_NAME="$2"; shift 2 ;;
        --tenant-id)
            AZURE_TENANT_ID="$2"; shift 2 ;;
        --client-id)
            AZURE_CLIENT_ID="$2"; shift 2 ;;
        --client-secret)
            AZURE_CLIENT_SECRET="$2"; shift 2 ;;
        --dry-run)
            DRY_RUN=true; shift ;;
        --help|-h)
            usage ;;
        *)
            echo "Unknown option: $1"
            usage ;;
    esac
done

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"
}

error() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $*" >&2
}

authenticate_azure() {
    log "Authenticating with Azure..."
    if ! az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" --tenant "$AZURE_TENANT_ID" >/dev/null 2>&1; then
        error "Azure authentication failed"
        return 1
    fi
    log "Azure authentication successful"
}

download_certificate() {
    local cert_name="$1"
    local output_file="$2"
    
    log "Downloading certificate '$cert_name' from Key Vault '$KEYVAULT_NAME'"
    
    if $DRY_RUN; then
        log "[DRY-RUN] Would download certificate $cert_name to $output_file"
        return 0
    fi
    
    if ! az keyvault certificate download \
        --vault-name "$KEYVAULT_NAME" \
        --name "$cert_name" \
        --file "$output_file" \
        --encoding PFX >/dev/null 2>&1; then
        error "Failed to download certificate '$cert_name'"
        return 1
    fi
    
    log "Successfully downloaded certificate '$cert_name'"
    return 0
}

extract_certificate_files() {
    local pfx_file="$1"
    local cert_file="$2"
    local key_file="$3"
    # Secret sourced from environment / Key Vault only — never hardcoded.
    local pfx_password="${KORE_MTLS_CERT_PASSWORD:-}"
    if [[ -z "$pfx_password" ]]; then
        log "KORE_MTLS_CERT_PASSWORD not set; attempting password-less PFX extraction only (no hardcoded password)"
    fi
    
    log "Extracting certificate and key from PFX file"
    
    if $DRY_RUN; then
        log "[DRY-RUN] Would extract certificate to $cert_file and key to $key_file"
        return 0
    fi
    
    local binary_pfx="${pfx_file}.binary"
    if ! base64 -d "$pfx_file" > "$binary_pfx" 2>/dev/null; then
        error "Failed to decode base64 PFX file"
        return 1
    fi
    
    if openssl pkcs12 -in "$binary_pfx" -clcerts -nokeys -out "$cert_file" -nodes -passin "pass:$pfx_password" >/dev/null 2>&1 && \
       openssl pkcs12 -in "$binary_pfx" -nocerts -nodes -out "$key_file" -passin "pass:$pfx_password" >/dev/null 2>&1; then
        rm -f "$binary_pfx"
        log "Successfully extracted certificate and key files with password"
        return 0
    fi
    
    if openssl pkcs12 -in "$binary_pfx" -clcerts -nokeys -out "$cert_file" -nodes >/dev/null 2>&1 && \
       openssl pkcs12 -in "$binary_pfx" -nocerts -nodes -out "$key_file" >/dev/null 2>&1; then
        rm -f "$binary_pfx"
        log "Successfully extracted certificate and key files without password"
        return 0
    fi
    
    rm -f "$binary_pfx"
    
    error "Failed to extract certificate from PFX (tried with and without password)"
    return 1
}

create_tls_secret() {
    local secret_name="$1"
    local cert_file="$2"
    local key_file="$3"
    
    log "Creating TLS secret '$secret_name' in namespace '$NAMESPACE'"
    
    if $DRY_RUN; then
        log "[DRY-RUN] Would create TLS secret $secret_name"
        return 0
    fi
    
    kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - >/dev/null 2>&1
    
    kubectl -n "$NAMESPACE" delete secret "$secret_name" >/dev/null 2>&1 || true
    
    if ! kubectl -n "$NAMESPACE" create secret tls "$secret_name" \
        --cert="$cert_file" \
        --key="$key_file" >/dev/null 2>&1; then
        error "Failed to create TLS secret '$secret_name'"
        return 1
    fi
    
    log "Successfully created TLS secret '$secret_name'"
    return 0
}

get_certificate_domains() {
    local cert_file="$1"
    
    if $DRY_RUN; then
        echo "*.korenet.cloud korenet.cloud *.korenet.vip korenet.vip"
        return 0
    fi
    
    openssl x509 -in "$cert_file" -noout -text | \
        grep -E "DNS:" | \
        sed 's/ //g' | \
        sed 's/DNS://g' | \
        tr ',' '\n' | \
        sort -u
}

patch_ingress_tls() {
    local ingress_name="$1"
    local host="$2"
    local secret_name="$3"
    
    log "Patching ingress '$ingress_name' for host '$host' with secret '$secret_name'"
    
    if $DRY_RUN; then
        log "[DRY-RUN] Would patch ingress $ingress_name for host $host"
        return 0
    fi
    
    local tls_index
    tls_index=$(kubectl get ingress "$ingress_name" -n "$NAMESPACE" -o json 2>/dev/null | \
        jq -r --arg host "$host" '.spec.tls | to_entries[] | select(.value.hosts[]? == $host) | .key' 2>/dev/null || echo "")
    
    if [ -n "$tls_index" ] && [ "$tls_index" != "null" ]; then
        kubectl patch ingress "$ingress_name" -n "$NAMESPACE" \
            --type='json' \
            -p="[{\"op\": \"replace\", \"path\": \"/spec/tls/$tls_index/secretName\", \"value\": \"$secret_name\"}]" >/dev/null 2>&1
        log "Updated existing TLS entry for ingress '$ingress_name' host '$host'"
    else
        kubectl patch ingress "$ingress_name" -n "$NAMESPACE" \
            --type='json' \
            -p="[{\"op\":\"add\",\"path\":\"/spec/tls/-\",\"value\":{\"hosts\":[\"$host\"],\"secretName\":\"$secret_name\"}}]" >/dev/null 2>&1
        log "Added new TLS entry for ingress '$ingress_name' host '$host'"
    fi
}

update_ingresses() {
    local secret_name="$1"
    local domains="$2"
    
    log "Updating ingresses with TLS secret '$secret_name'"
    
    if $DRY_RUN; then
        log "[DRY-RUN] Would update ingresses for domains: $domains"
        return 0
    fi
    
    local ingresses
    ingresses=$(kubectl get ingress -n "$NAMESPACE" -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || echo "")
    
    if [ -z "$ingresses" ]; then
        log "No ingresses found in namespace '$NAMESPACE'"
        return 0
    fi
    
    for ingress in $ingresses; do
        local hosts
        hosts=$(kubectl get ingress "$ingress" -n "$NAMESPACE" -o jsonpath='{.spec.rules[*].host}' 2>/dev/null || echo "")
        
        for host in $hosts; do
            for domain in $domains; do
                if [[ "$host" == "$domain" ]] || \
                   [[ "$domain" == "*"* && "$host" == *"${domain#*.}" ]] || \
                   [[ "$host" == "$domain" ]]; then
                    patch_ingress_tls "$ingress" "$host" "$secret_name" || true
                fi
            done
        done
    done
}

process_certificate() {
    local cert_name="$1"
    local secret_name="$2"
    
    log "Processing certificate '$cert_name' -> secret '$secret_name'"
    
    local temp_dir="/tmp/korenet-certs-$$"
    mkdir -p "$temp_dir"
    
    local pfx_file="$temp_dir/${cert_name}.pfx"
    local cert_file="$temp_dir/${cert_name}.crt"
    local key_file="$temp_dir/${cert_name}.key"
    
    if ! download_certificate "$cert_name" "$pfx_file"; then
        rm -rf "$temp_dir"
        return 1
    fi
    
    if ! extract_certificate_files "$pfx_file" "$cert_file" "$key_file"; then
        rm -rf "$temp_dir"
        return 1
    fi
    
    if ! create_tls_secret "$secret_name" "$cert_file" "$key_file"; then
        rm -rf "$temp_dir"
        return 1
    fi
    
    local domains
    domains=$(get_certificate_domains "$cert_file")
    
    update_ingresses "$secret_name" "$domains"
    
    rm -rf "$temp_dir"
    log "Successfully processed certificate '$cert_name'"
}

main() {
    log "Starting enhanced TLS certificate deployment"
    log "Namespace: $NAMESPACE"
    log "Key Vault: $KEYVAULT_NAME"
    log "Dry Run: $DRY_RUN"
    
    if ! authenticate_azure; then
        error "Authentication failed"
        exit 1
    fi
    
    local certificates=(
        "wildcardcloudcert2a355947-4abf-421a-88e0-80df83a72a94:korenetcloud"
        "korenetvipe7163959-e107-4c59-a9bb-34d9ee14705c:korenetvip"
    )
    
    local success=true
    
    for cert_mapping in "${certificates[@]}"; do
        local cert_name="${cert_mapping%:*}"
        local secret_name="${cert_mapping#*:}"
        
        if ! process_certificate "$cert_name" "$secret_name"; then
            error "Failed to process certificate '$cert_name'"
            success=false
        fi
    done
    
    if $success; then
        log "✅ All certificates processed successfully"
        echo "✅ Certificates applied and Ingresses patched!"
    else
        error "❌ Some certificates failed to process"
        exit 1
    fi
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi
