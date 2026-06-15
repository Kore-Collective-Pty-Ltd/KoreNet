#!/bin/bash

set -e

echo "🌍 Deploying KoreNet to West US Cluster..."

export NAMESPACE="korenet-prod"
export CLUSTER_NAME="akskoreneet-westus"
export RESOURCE_GROUP="korenetprod-westus"

echo "🔐 Authenticating with Azure..."
if [ -n "$AZURE_CLIENT_ID" ] && [ -n "$AZURE_CLIENT_SECRET" ] && [ -n "$AZURE_TENANT_ID" ]; then
    az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" --tenant "$AZURE_TENANT_ID"
else
    echo "⚠️  Service principal credentials not found, using interactive login..."
    az login
fi

echo "🔧 Getting AKS credentials..."
az aks get-credentials --resource-group "$RESOURCE_GROUP" --name "$CLUSTER_NAME" --overwrite-existing

echo "📦 Creating namespace..."
kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -

echo "🔒 Checking cert-manager..."
if ! kubectl get namespace cert-manager >/dev/null 2>&1; then
    echo "Installing cert-manager..."
    kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.13.0/cert-manager.yaml
    kubectl wait --for=condition=ready pod -l app=cert-manager -n cert-manager --timeout=300s
fi

echo "🌐 Checking ingress-nginx..."
if ! kubectl get namespace ingress-nginx >/dev/null 2>&1; then
    echo "Installing ingress-nginx..."
    kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.8.2/deploy/static/provider/cloud/deploy.yaml
    kubectl wait --for=condition=ready pod -l app.kubernetes.io/component=controller -n ingress-nginx --timeout=300s
fi

echo "📋 Updating Helm dependencies..."
cd Infrastructure/helm/korenet-umbrella
helm dependency update

echo "🚀 Deploying KoreNet to West US cluster..."
helm upgrade --install sahara-sands . \
    --namespace "$NAMESPACE" \
    --values values.yaml \
    --values ../prod-values-akskoreneet.yaml \
    --set global.environment=production \
    --set korenet-api.enabled=true \
    --set fabric-data.enabled=true \
    --set treasury.enabled=true \
    --set koreid.enabled=true \
    --set korevalues.enabled=true \
    --set lick.enabled=true \
    --set stablecoin.enabled=true \
    --set koredoctor.enabled=true \
    --timeout=600s \
    --wait

echo "⏳ Waiting for deployments to be ready..."
kubectl wait --for=condition=available deployment --all -n "$NAMESPACE" --timeout=600s

echo "🔍 Checking ingress status..."
kubectl get ingress -n "$NAMESPACE"

echo "🌐 Getting external IP..."
EXTERNAL_IP=$(kubectl get service ingress-nginx-controller -n ingress-nginx -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
echo "West US External IP: $EXTERNAL_IP"

echo "🧪 Testing vault creation endpoint..."
echo "Testing vault creation at $EXTERNAL_IP..."
curl -k -s -o /dev/null -w "%{http_code}" https://$EXTERNAL_IP/api/vault/paylockx -H "Host: api.korenet.cloud" || echo "Endpoint not ready yet"

echo "✅ KoreNet West US deployment completed!"
echo ""
echo "🌍 API Endpoint: https://$EXTERNAL_IP (Host: api.korenet.cloud)"
echo "📊 External IP: $EXTERNAL_IP"
echo ""
echo "🔧 To check deployment status:"
echo "kubectl get pods -n $NAMESPACE"
echo "kubectl get ingress -n $NAMESPACE"
echo "kubectl logs -l app.kubernetes.io/name=korenet-api -n $NAMESPACE"
