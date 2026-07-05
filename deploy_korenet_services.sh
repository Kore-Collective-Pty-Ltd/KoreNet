#!/bin/bash


set -euo pipefail

echo "🚀 KoreNet Services Deployment"
echo "============================="

if ! kubectl cluster-info &>/dev/null; then
    echo "❌ Kubernetes cluster not accessible. Please configure kubectl first."
    echo "   Run: az aks get-credentials --resource-group korenetprod --name akskoreneet"
    exit 1
fi

if ! command -v helm &>/dev/null; then
    echo "❌ Helm not found. Please install Helm first."
    exit 1
fi

if ! kubectl get namespace korenet &>/dev/null; then
    echo "📦 Creating korenet namespace..."
    kubectl create namespace korenet
fi

if ! kubectl get deployment -n ingress-nginx ingress-nginx-controller &>/dev/null; then
    echo "🔄 Deploying NGINX Ingress Controller..."
    helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
    helm repo update
    helm install ingress-nginx ingress-nginx/ingress-nginx \
        --namespace ingress-nginx \
        --create-namespace \
        --set controller.service.loadBalancerIP=4.157.37.241
else
    echo "✅ NGINX Ingress Controller is already deployed"
fi

if ! kubectl get deployment -n cert-manager cert-manager &>/dev/null; then
    echo "🔄 Deploying cert-manager..."
    helm repo add jetstack https://charts.jetstack.io
    helm repo update
    helm install cert-manager jetstack/cert-manager \
        --namespace cert-manager \
        --create-namespace \
        --set installCRDs=true
fi

echo "🔄 Building and deploying KoreNet services..."
cd ~/repos/KoreNet

echo "🐳 Building Docker images..."
cd ~/repos/KoreNet/Infrastructure/helm && ./build-images.sh && cd -

echo "🚀 Deploying KoreNet services..."
cd ~/repos/KoreNet/Infrastructure/helm && ./deploy-umbrella.sh && cd -

echo "⏳ Waiting for services to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment -l app=korenet -n korenet

echo "🔍 Checking API health..."
API_IP=$(kubectl get svc -n ingress-nginx nginx-ingress-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
if curl -s --fail --max-time 10 "http://${API_IP}/health" &>/dev/null; then
    echo "✅ KoreNet API is healthy!"
else
    echo "⚠️ KoreNet API is not responding. Please check the logs."
    kubectl logs -n korenet -l app=korenet-api --tail=100
fi

echo "✅ Deployment completed!"
echo "📝 Next steps:"
echo "  1. Run the transfer scripts to execute the cryptocurrency transfers"
echo "  2. Verify the transfers on the blockchain explorers"
