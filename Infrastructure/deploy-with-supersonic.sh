#!/bin/bash

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INJECT_SCRIPT="$SCRIPT_DIR/auto-inject-supersonic.sh"

log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $1"
}

deploy_with_supersonic() {
    local manifest_path=$1
    local namespace=${2:-default}
    
    log "Deploying $manifest_path with automatic Supersonic injection..."
    
    local temp_dir=$(mktemp -d)
    trap "rm -rf $temp_dir" EXIT
    
    if [ -f "$manifest_path" ]; then
        cp "$manifest_path" "$temp_dir/"
    elif [ -d "$manifest_path" ]; then
        cp -r "$manifest_path"/* "$temp_dir/"
    else
        log "Error: $manifest_path not found"
        return 1
    fi
    
    bash "$INJECT_SCRIPT" "$temp_dir"
    
    log "Applying manifests to namespace: $namespace"
    kubectl apply -f "$temp_dir" -n "$namespace"
    
    log "Deployment complete!"
}

helm_deploy_with_supersonic() {
    local chart_path=$1
    local release_name=$2
    local namespace=${3:-default}
    shift 3
    local extra_args="$@"
    
    log "Deploying Helm chart $chart_path as $release_name with Supersonic..."
    
    local supersonic_values="--set supersonic.enabled=true \
        --set supersonic.batchSize=1000 \
        --set supersonic.parallelDownloads=8 \
        --set supersonic.parallelValidations=16"
    
    helm upgrade --install "$release_name" "$chart_path" \
        --namespace "$namespace" \
        --create-namespace \
        $supersonic_values \
        $extra_args
    
    log "Helm deployment complete!"
}

main() {
    local command=$1
    shift
    
    case "$command" in
        kubectl)
            deploy_with_supersonic "$@"
            ;;
        helm)
            helm_deploy_with_supersonic "$@"
            ;;
        webhook)
            log "Deploying Supersonic mutating webhook..."
            kubectl apply -f "$SCRIPT_DIR/k8s/supersonic-mutating-webhook.yaml"
            log "Webhook deployed! All future deployments will automatically have Supersonic injected."
            ;;
        *)
            echo "Usage: $0 {kubectl|helm|webhook} [args...]"
            echo ""
            echo "Commands:"
            echo "  kubectl <manifest_path> [namespace]  - Deploy manifests with Supersonic injection"
            echo "  helm <chart_path> <release_name> [namespace] [extra_args...]  - Deploy Helm chart with Supersonic"
            echo "  webhook  - Deploy Kubernetes mutating webhook for automatic injection"
            echo ""
            echo "Examples:"
            echo "  $0 kubectl manifests/validators/ korenet-validators"
            echo "  $0 helm ./charts/validator my-validator korenet-validators"
            echo "  $0 webhook"
            exit 1
            ;;
    esac
}

if [ "${BASH_SOURCE[0]}" == "${0}" ]; then
    main "$@"
fi
