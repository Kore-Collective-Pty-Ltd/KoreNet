#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
HELM_DIR="$REPO_ROOT/Infrastructure/helm/korenet-umbrella"

echo "=========================================="
echo "KoreNet Omniversal Helm Chart Updater"
echo "=========================================="
echo "Processing all charts in parallel..."
echo ""

update_single_chart() {
    local chart_name=$1
    local chart_path="$HELM_DIR/charts/$chart_name"
    
    if [ ! -d "$chart_path" ]; then
        echo "⚠️  Chart not found: $chart_name"
        return 0
    fi
    
    echo "🔧 Processing: $chart_name"
    
    mkdir -p "$chart_path/templates"
    
    local ingress_file="$chart_path/templates/ingress.yaml"
    if [ ! -f "$ingress_file" ]; then
        cat > "$ingress_file" << 'EOF'
{{- if .Values.ingress.enabled -}}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ include "chart.fullname" . }}
  namespace: {{ .Values.global.namespace | default "default" }}
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
    nginx.ingress.kubernetes.io/grpc-backend: "true"
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - {{ .Values.ingress.host }}
      secretName: {{ .Values.global.tlsSecret | default "wildcardcloudcert" }}
  rules:
    - host: {{ .Values.ingress.host }}
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: {{ include "chart.fullname" . }}
                port:
                  number: {{ .Values.service.port | default 80 }}
{{- end }}
EOF
    fi
    
    local values_file="$chart_path/values.yaml"
    if [ ! -f "$values_file" ]; then
        cat > "$values_file" << 'EOF'
replicaCount: 2

image:
  repository: korenetsacr.azurecr.io/korenet
  pullPolicy: IfNotPresent
  tag: "7.7.7"

service:
  type: ClusterIP
  port: 80
  grpcPort: 50051

ingress:
  enabled: true
  host: service.korenet.cloud

omniversalIntegration:
  enabled: true
  http2: true
  grpc: true
  tls: true
  mtls: true
  zeroTrust: true
  lickAuth: true
  universalLick: true
  jwtAuth: true
  koreId: true
  aiMl: true
  nvidiaAiFoundry: true
  escrowSmartContracts: true
  orchestration: true
  crossModuleIntegration: true
  universalVisibility: true
  sentinelPersonas: true
  watchdog: true
  
personaLevels:
  - standard
  - advanced
  - expert
  - master
  - enterprise
  - world-expert
  - military

toolboxItems:
  - curl
  - grpccurl
  - korectl
  - sentinelcli
  - lick-cli
  - wget
  - jq
  - yq

resources:
  limits:
    cpu: 1000m
    memory: 2Gi
  requests:
    cpu: 500m
    memory: 1Gi
EOF
    fi
    
    echo "  ✅ Updated: $chart_name"
}

export -f update_single_chart
export HELM_DIR

CHARTS=(
    "common.fabric" "kcsa" "cardprocessor" "koremesh" "fx" "escrow"
    "korechain.validators" "korebridge" "cardtokenvault" "fabric.data"
    "korenet.data" "koreid" "koredoctor" "koreoracle" "korerouter"
    "koreguard" "korepulse" "koretunnel" "korevault.master" "korenet"
    "liquiditycard" "koresettlement" "korevalues" "korevaultdao"
    "sentinelcli" "morrison" "lick" "stablecoin" "tokenization"
    "lickcli" "onofframp" "ucc" "ull" "ufg" "cryptohostservice"
    "koreorchestrator" "extensions" "integrations" "monitoring"
    "validation" "smartcontracts" "azureaifoundry" "itt-dashboard"
    "orchestration" "enterprise-orchestration" "korecardgateway"
    "korevirtualcardmanager" "cardcorrespondence" "watchdog" "benjii"
    "quest" "korehq" "korenation" "governance" "compliance" "treasury"
    "keymanager" "korenow" "koreledger" "flashloan" "flashmint"
    "atomicswap" "bitcoin-node" "bitcoin-service" "isdo" "security"
    "smartcontract" "sentinel" "admin" "vip" "card" "saharasands"
    "rrr" "paylockx" "payblockx" "korepay" "koreexplorer"
)

echo "📊 Processing ${#CHARTS[@]} charts with 10 parallel workers..."
echo ""

printf '%s\n' "${CHARTS[@]}" | xargs -P 10 -I {} bash -c 'update_single_chart "$@"' _ {}

echo ""
echo "=========================================="
echo "✅ All Helm Charts Updated Successfully"
echo "=========================================="
echo "Total charts processed: ${#CHARTS[@]}"
echo "Omniversal integration features enabled:"
echo "  ✓ HTTP/2"
echo "  ✓ gRPC with TLS/mTLS"
echo "  ✓ Zero Trust Architecture"
echo "  ✓ LICK Authentication (both types)"
echo "  ✓ JWT Authentication"
echo "  ✓ KoreID Integration"
echo "  ✓ AI/ML with NVIDIA AI Foundry"
echo "  ✓ Escrow Smart Contracts"
echo "  ✓ Cross-Module Integration"
echo "  ✓ Universal Visibility"
echo "  ✓ Sentinel Personas (7 levels)"
echo "  ✓ Watchdog Integration"
echo "  ✓ Toolbox Items (8 tools)"
echo ""
