#!/bin/bash
set -e

echo "=== Executing 100K ZAR FNB Payment via AKS ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get credentials for akskoreneet
echo "Getting AKS credentials..."
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --admin 2>/dev/null

# Check fabric-data pods
echo ""
echo "=== Checking Fabric.Data Pods ==="
kubectl get pods -n default | grep -i fabric || true

# Check korenet-api pods
echo ""
echo "=== Checking KoreNet API Pods ==="
kubectl get pods -n default | grep -i korenet-api || true
kubectl get pods -n korenet | grep -i api || true

# Get services
echo ""
echo "=== Available Services ==="
kubectl get svc -n default | grep -E "(fabric|korenet)" || true
kubectl get svc -n korenet | grep -E "(api|fabric)" || true

# Check ingresses
echo ""
echo "=== Ingresses ==="
kubectl get ingress -n default || true
kubectl get ingress -n korenet || true

# Try to get JWT secret from cluster
echo ""
echo "=== Getting JWT Secret from Cluster ==="
JWT_SECRET=$(kubectl get secret korenet-secrets -n korenet -o jsonpath='{.data.jwt-secret-key}' 2>/dev/null | base64 -d || echo "")
if [ -z "$JWT_SECRET" ]; then
    JWT_SECRET=$(kubectl get secret korenet-secrets -n default -o jsonpath='{.data.jwt-secret-key}' 2>/dev/null | base64 -d || echo "")
fi
echo "JWT Secret found: ${#JWT_SECRET} characters"

# Check what endpoints are available in fabric-data
echo ""
echo "=== Checking Fabric.Data Service Endpoints ==="
FABRIC_POD=$(kubectl get pods -n default -l app=fabric-data -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
if [ -z "$FABRIC_POD" ]; then
    FABRIC_POD=$(kubectl get pods -n default | grep fabric-data | head -1 | awk '{print $1}')
fi

if [ -n "$FABRIC_POD" ]; then
    echo "Found Fabric.Data pod: $FABRIC_POD"
    
    # Check the pod's environment
    echo ""
    echo "Pod environment variables:"
    kubectl exec -n default "$FABRIC_POD" -- env | grep -E "(API|URL|PORT|HOST)" 2>/dev/null | head -20 || true
    
    # Try to curl the internal endpoint
    echo ""
    echo "Testing internal health endpoint..."
    kubectl exec -n default "$FABRIC_POD" -- curl -s http://localhost:80/health 2>/dev/null || true
    kubectl exec -n default "$FABRIC_POD" -- curl -s http://localhost:8080/health 2>/dev/null || true
fi

# Try port-forward to fabric-data and execute payment
echo ""
echo "=== Setting up port-forward to Fabric.Data ==="
FABRIC_SVC=$(kubectl get svc -n default | grep fabric-data | awk '{print $1}' | head -1)
if [ -n "$FABRIC_SVC" ]; then
    echo "Found service: $FABRIC_SVC"
    kubectl get svc "$FABRIC_SVC" -n default -o yaml | grep -E "(port|targetPort)" || true
fi

