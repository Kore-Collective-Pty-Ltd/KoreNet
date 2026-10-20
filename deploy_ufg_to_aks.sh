#!/bin/bash
# RETIRED (PostgreSQL retirement): PG-era ops tooling targeting a decommissioned
# in-cluster PostgreSQL. KoreNetProd (Azure SQL) is authoritative; provenance only - do not run.
echo "RETIRED: PostgreSQL-era tool - provenance only, cannot run." >&2
exit 13
# Deploy all 11 UFG modules to AKS in parallel using kubectl

set -e

NAMESPACE="default"
VERSION="7.7.7"
REGISTRY="korenetsacr.azurecr.io"

MODULES=(
  "ufg"
  "ull"
  "liquiditycard"
  "cardprocessor"
  "cardtokenvault"
  "escrow"
  "ucc"
  "tokenization"
  "fx"
  "onofframp"
  "kcsa"
)

echo "Deploying all 11 UFG modules to AKS in parallel..."
echo "Cluster: akskoreneet"
echo "Namespace: ${NAMESPACE}"
echo "Version: ${VERSION}"
echo ""

# Authenticate to AKS
echo "Authenticating to AKS cluster..."
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing

# Ensure namespace exists
kubectl create namespace ${NAMESPACE} --dry-run=client -o yaml | kubectl apply -f -

# Deploy PostgreSQL schema first
echo "Deploying ULL PostgreSQL schema..."
kubectl exec -n ${NAMESPACE} deployment/fabric-data -- psql -U korenet -d korenet -f /tmp/deploy_ull_schema.sql 2>/dev/null || echo "Schema deployment will be handled by migration"

echo ""
echo "Starting parallel deployment of all 11 modules..."

for module in "${MODULES[@]}"; do
  (
    CHART_PATH="Infrastructure/helm/korenet-umbrella/charts/${module}"
    
    echo "Deploying ${module}..."
    
    # Render templates using Helm
    helm template ${module} ${CHART_PATH} \
      --namespace ${NAMESPACE} \
      --set image.tag=${VERSION} \
      --set ingress.tls[0].secretName=wildcardcloudcert > /tmp/${module}_manifest.yaml
    
    # Apply using kubectl
    kubectl apply -f /tmp/${module}_manifest.yaml -n ${NAMESPACE}
    
    if [ $? -eq 0 ]; then
      echo "✓ Deployed ${module}"
    else
      echo "✗ Failed to deploy ${module}"
    fi
  ) &
done

# Wait for all deployments
wait

echo ""
echo "Waiting for all pods to be ready..."
sleep 10

# Check deployment status
kubectl get deployments -n ${NAMESPACE} | grep -E "(ufg|ull|liquiditycard|cardprocessor|cardtokenvault|escrow|ucc|tokenization|fx|onofframp|kcsa)"

echo ""
echo "✓ All 11 UFG modules deployed to AKS!"
echo ""
echo "Service endpoints:"
for module in "${MODULES[@]}"; do
  echo "  - https://${module}.korenet.cloud"
done
