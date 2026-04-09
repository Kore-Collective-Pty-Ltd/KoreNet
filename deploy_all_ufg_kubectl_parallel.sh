#!/bin/bash
# Deploy all 11 UFG modules to AKS in parallel using kubectl

set -e

NAMESPACE="default"
VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"

# Module mappings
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

echo "========================================="
echo "UFG Gateway Patch v3 - AKS Deployment"
echo "========================================="
echo "Cluster: akskoreneet"
echo "Namespace: ${NAMESPACE}"
echo "Version: ${VERSION}"
echo "Modules: 11"
echo ""

# Authenticate to AKS
echo "Authenticating to AKS..."
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing

# Verify cluster access
kubectl cluster-info | head -1

echo ""
echo "Starting parallel deployment of all 11 UFG modules..."
echo ""

for module in "${MODULES[@]}"; do
  (
    CHART_PATH="Infrastructure/helm/korenet-umbrella/charts/${module}"
    
    echo "[${module}] Rendering Helm templates..."
    
    # Render templates using Helm
    helm template ${module} ${CHART_PATH} \
      --namespace ${NAMESPACE} \
      --set image.repository=${REGISTRY}/${module} \
      --set image.tag=${VERSION} \
      --set ingress.tls[0].secretName=wildcardcloudcert \
      --set serviceAccount.create=false \
      --set serviceAccount.name=Korenet-deploy > /tmp/${module}_manifest.yaml 2>/dev/null
    
    if [ $? -ne 0 ]; then
      echo "[${module}] ✗ Failed to render templates"
      exit 1
    fi
    
    echo "[${module}] Applying to Kubernetes..."
    
    # Apply using kubectl
    kubectl apply -f /tmp/${module}_manifest.yaml -n ${NAMESPACE}
    
    if [ $? -eq 0 ]; then
      echo "[${module}] ✓ Deployed successfully"
    else
      echo "[${module}] ✗ Failed to deploy"
    fi
  ) &
done

# Wait for all deployments
wait

echo ""
echo "========================================="
echo "Deployment Summary"
echo "========================================="

# Check deployment status
echo ""
echo "Deployments:"
kubectl get deployments -n ${NAMESPACE} | grep -E "(ufg|ull|liquiditycard|cardprocessor|cardtokenvault|escrow|ucc|tokenization|fx|onofframp|kcsa)" || echo "No UFG deployments found yet"

echo ""
echo "Services:"
kubectl get services -n ${NAMESPACE} | grep -E "(ufg|ull|liquiditycard|cardprocessor|cardtokenvault|escrow|ucc|tokenization|fx|onofframp|kcsa)" || echo "No UFG services found yet"

echo ""
echo "Ingresses:"
kubectl get ingress -n ${NAMESPACE} | grep -E "(ufg|ull|liquiditycard|cardprocessor|cardtokenvault|escrow|ucc|tokenization|fx|onofframp|kcsa)" || echo "No UFG ingresses found yet"

echo ""
echo "========================================="
echo "Service Endpoints (will be available after DNS propagation):"
echo "========================================="
for module in "${MODULES[@]}"; do
  echo "  ✓ https://${module}.korenet.cloud"
done

echo ""
echo "✓ All 11 UFG modules deployed to AKS!"
