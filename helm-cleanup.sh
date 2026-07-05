#!/usr/bin/env bash

HELM_HOME_DIR="${HELM_CACHE_HOME:-$HOME/.cache/helm}"  # Local Helm cache directory with fallback
KUBECTL_TIMEOUT=30  # Timeout for kubectl commands in seconds

die() {
    echo "ERROR: $*" >&2
    exit 1
}

check_dependencies() {
    local missing=()
    for cmd in kubectl helm jq; do
        if ! command -v "$cmd" &> /dev/null; then
            missing+=("$cmd")
        fi
    done
    
    if [ ${#missing[@]} -gt 0 ]; then
        die "Missing required tools: ${missing[*]}"
    fi
}

check_dependencies

echo "=== Helm Release Cleanup Script ==="

echo -e "\n[1/3] Removing all Helm release locks in all namespaces..."
kubectl get configmap --all-namespaces -o jsonpath='{range .items[*]}{.metadata.namespace}{"|"}{.metadata.name}{"\n"}{end}' 2>/dev/null | \
while IFS='|' read -r namespace cm; do
    if [ -z "$namespace" ] || [ -z "$cm" ]; then
        continue
    fi
    
    if kubectl get configmap "$cm" -n "$namespace" --request-timeout="${KUBECTL_TIMEOUT}s" -o jsonpath='{.metadata.annotations}' 2>/dev/null | \
       grep -q "helm.sh/release-lock"; then
        echo "Deleting lock ConfigMap: $cm in namespace: $namespace"
        if ! kubectl delete configmap "$cm" -n "$namespace" --request-timeout="${KUBECTL_TIMEOUT}s" --ignore-not-found=true; then
            echo "WARNING: Failed to delete ConfigMap $cm in $namespace"
        fi
    fi
done

echo -e "\n[2/3] Removing all local Helm lock files in cache directory '$HELM_HOME_DIR'..."
if [ -d "$HELM_HOME_DIR" ]; then
    find "$HELM_HOME_DIR" -type f -name "*.lock" -exec rm -fv {} \;
else
    echo "WARNING: Helm cache directory not found at $HELM_HOME_DIR"
fi

echo -e "\n[3/3] Detecting and fixing stuck Helm releases..."
stuck_releases=$(helm list -A -o json 2>/dev/null | \
    jq -r '.[] | select(.status=="pending-upgrade" or .status=="pending-install" or .status=="pending-rollback") | "\(.namespace)|\(.name)"')

if [ -z "$stuck_releases" ]; then
    echo "No stuck releases found."
else
    echo "Found stuck releases:"
    echo "$stuck_releases" | column -t -s "|" -N "NAMESPACE,RELEASE"
    
    echo -e "\nAttempting to fix stuck releases..."
    echo "$stuck_releases" | while IFS='|' read -r namespace release; do
        echo "Fixing $release in $namespace..."
        helm rollback "$release" -n "$namespace" --cleanup-on-fail --force 2>/dev/null || \
        helm uninstall "$release" -n "$namespace" --timeout 5m0s 2>/dev/null || \
        echo "WARNING: Failed to fix release $release in $namespace"
    done
fi

echo -e "\nCleanup completed successfully."
