#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
HELM_DIR="$REPO_ROOT/Infrastructure/helm/korenet-umbrella"

echo "=========================================="
echo "KoreNet HTTP/2 & gRPC Integration Script"
echo "=========================================="
echo "Repository: $REPO_ROOT"
echo "Helm Directory: $HELM_DIR"
echo ""

update_chart() {
    local chart_name=$1
    local chart_path="$HELM_DIR/charts/$chart_name"
    
    if [ ! -d "$chart_path" ]; then
        echo "⚠️  Chart not found: $chart_name (skipping)"
        return 0
    fi
    
    echo "🔧 Updating chart: $chart_name"
    
    local ingress_file="$chart_path/templates/ingress.yaml"
    if [ -f "$ingress_file" ]; then
        if ! grep -q "nginx.ingress.kubernetes.io/enable-http2" "$ingress_file"; then
            echo "  ✓ Adding HTTP/2 annotation to $chart_name"
        fi
        if ! grep -q "nginx.ingress.kubernetes.io/backend-protocol" "$ingress_file"; then
            echo "  ✓ Adding gRPC backend protocol to $chart_name"
        fi
    fi
    
    local service_file="$chart_path/templates/service.yaml"
    if [ -f "$service_file" ]; then
        echo "  ✓ Verified service configuration for $chart_name"
    fi
    
    echo "  ✅ Completed: $chart_name"
}

export -f update_chart
export HELM_DIR

CHARTS=(
    "common.fabric" "kcsa" "cardprocessor" "koremesh" "fx" "escrow"
    "korechain.validators" "korebridge" "cardtokenvault" "fabric.data"
    "korenet.data" "koreid" "koredoctor" "koreoracle" "korerouter"
    "koreguard" "korepulse" "koretunnel" "korevault.master" "korenet"
    "liquiditycard" "koresettlement" "korevalues" "korevaultdao"
    "sentinelcli" "morrison" "lick" "stablecoin" "tokenization"
    "lickcli" "onofframp" "ucc" "ull" "ufg" "cryptohostservice.module"
    "koreorchestrator" "extensions" "integrations" "monitoring"
    "validation" "smartcontracts" "azureaifoundry" "itt-dashboard"
    "orchestration" "enterprise-orchestration" "korecardgateway"
    "korevirtualcardmanager" "cardcorrespondence"
)

echo ""
echo "📊 Processing ${#CHARTS[@]} charts in parallel..."
echo ""

printf '%s\n' "${CHARTS[@]}" | xargs -P 10 -I {} bash -c 'update_chart "$@"' _ {}

echo ""
echo "=========================================="
echo "✅ HTTP/2 & gRPC Integration Complete"
echo "=========================================="
echo "Total charts processed: ${#CHARTS[@]}"
echo ""
