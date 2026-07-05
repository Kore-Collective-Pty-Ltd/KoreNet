#!/bin/bash

# KoreNet Transaction Processor Deployment Script
# Deploys the transaction processor integration to Kubernetes

set -e

echo "🚀 Starting KoreNet Transaction Processor deployment..."

# Check if kubectl is available
if ! command -v kubectl &> /dev/null; then
    echo "❌ kubectl is not installed or not in PATH"
    exit 1
fi

# Check if namespace exists, create if not
if ! kubectl get namespace korenet &> /dev/null; then
    echo "📦 Creating korenet namespace..."
    kubectl create namespace korenet
else
    echo "✅ korenet namespace exists"
fi

# Apply configuration and secrets
echo "⚙️  Applying transaction processor configuration..."
kubectl apply -f k8s/transaction-processor.yaml

# Wait for deployment to be ready
echo "⏳ Waiting for transaction processor deployment to be ready..."
kubectl rollout status deployment/korenet-transaction-processor -n korenet --timeout=300s

# Check if pods are running
echo "🔍 Checking pod status..."
kubectl get pods -n korenet -l app=korenet-transaction-processor

# Display service information
echo "🌐 Service information:"
kubectl get service korenet-transaction-processor-service -n korenet

# Display ingress information
echo "🔗 Ingress information:"
kubectl get ingress korenet-transaction-processor-ingress -n korenet

# Test health endpoints
echo "🏥 Testing health endpoints..."
POD_NAME=$(kubectl get pods -n korenet -l app=korenet-transaction-processor -o jsonpath="{.items[0].metadata.name}")

if [ ! -z "$POD_NAME" ]; then
    echo "Testing health endpoints on pod: $POD_NAME"
    
    # Test liveness probe
    if kubectl exec -n korenet $POD_NAME -- curl -f http://localhost:80/health/live > /dev/null 2>&1; then
        echo "✅ Liveness probe: OK"
    else
        echo "❌ Liveness probe: FAILED"
    fi
    
    # Test readiness probe
    if kubectl exec -n korenet $POD_NAME -- curl -f http://localhost:80/health/ready > /dev/null 2>&1; then
        echo "✅ Readiness probe: OK"
    else
        echo "❌ Readiness probe: FAILED"
    fi
    
    # Test main health endpoint
    if kubectl exec -n korenet $POD_NAME -- curl -f http://localhost:80/health > /dev/null 2>&1; then
        echo "✅ Health endpoint: OK"
    else
        echo "❌ Health endpoint: FAILED"
    fi
else
    echo "⚠️  No running pods found to test"
fi

# Display HPA status
echo "📊 HPA Status:"
kubectl get hpa korenet-transaction-processor-hpa -n korenet

# Display recent logs
echo "📋 Recent logs from transaction processor:"
kubectl logs -n korenet -l app=korenet-transaction-processor --tail=20

echo ""
echo "🎉 KoreNet Transaction Processor deployment completed!"
echo ""
echo "📚 API Documentation available at:"
echo "   https://processor.korenet.cloud/swagger"
echo ""
echo "🔧 Transaction Processor Endpoints:"
echo "   POST /api/transactionprocessor/process-batch"
echo "   POST /api/transactionprocessor/process-from-docs"
echo "   GET  /api/transactionprocessor/status/{processingId}"
echo "   GET  /api/transactionprocessor/settlement-report/{processingId}"
echo "   POST /api/transactionprocessor/webhook/transaction-event"
echo ""
echo "🔍 Monitoring:"
echo "   kubectl logs -f -n korenet -l app=korenet-transaction-processor"
echo "   kubectl get pods -n korenet -l app=korenet-transaction-processor"
echo ""
echo "🛠️  Configuration:"
echo "   kubectl get configmap transaction-processor-config -n korenet -o yaml"
echo "   kubectl get secret transaction-processor-secrets -n korenet"