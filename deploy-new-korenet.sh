#!/usr/bin/env bash
set -euo pipefail

echo "=== Deploying New KoreNet Modular Structure ==="

echo "Authenticating with Azure..."
az login --service-principal \
  -u "$(echo "$Azure_Service_Principal" | jq -r '.clientId')" \
  -p "$(echo "$Azure_Service_Principal" | jq -r '.clientSecret')" \
  --tenant "$(echo "$Azure_Service_Principal" | jq -r '.tenantId')" \
  --output none

echo "Getting AKS credentials..."
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --output none

echo ""
echo "Deploying to staging environment..."
kubectl apply -f src/KoreNet/k8s-deployment-staging.yaml

echo "Waiting for staging deployment to be ready..."
kubectl rollout status deployment/korenet-new -n korenet-staging --timeout=5m || true

echo ""
echo "Deploying to production environment..."
kubectl apply -f src/KoreNet/k8s-deployment-production.yaml

echo "Waiting for production deployment to be ready..."
kubectl rollout status deployment/korenet-new -n default --timeout=5m || true

echo ""
echo "=== Deployment Status ==="
echo ""
echo "Staging:"
kubectl get pods -n korenet-staging -l app=korenet-new
echo ""
echo "Production:"
kubectl get pods -n default -l app=korenet-new
echo ""
echo "=== Ingress Status ==="
echo ""
echo "Staging ingress:"
kubectl get ingress -n korenet-staging korenet-new
echo ""
echo "Production ingress:"
kubectl get ingress -n default korenet-new

echo ""
echo "=== Deployment Complete ==="
echo "Staging URL: https://staging-new.korenet.cloud"
echo "Production URL: https://new.korenet.cloud"
