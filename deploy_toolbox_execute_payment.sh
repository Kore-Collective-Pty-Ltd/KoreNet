#!/bin/bash
set -e

echo "=== Deploying Toolbox Pod for Server-Side Payment Execution ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get AKS credentials
echo "Getting AKS credentials..."
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing

# Check existing deployments
echo "Checking existing deployments..."
kubectl get deployments --all-namespaces 2>/dev/null | head -20 || echo "No deployments found"

# Check for korenet-api service
echo ""
echo "Looking for korenet-api service..."
kubectl get svc --all-namespaces 2>/dev/null | grep -i korenet || echo "No korenet services found"

# Check pods
echo ""
echo "Checking pods..."
kubectl get pods --all-namespaces 2>/dev/null | head -30 || echo "No pods found"

# Try to find any API pod
echo ""
echo "Looking for API pods..."
kubectl get pods --all-namespaces -o wide 2>/dev/null | grep -i api || echo "No API pods found"

# Deploy toolbox pod if needed
echo ""
echo "Deploying toolbox pod..."
cat << 'EOF' | kubectl apply -f - 2>/dev/null || echo "Failed to deploy toolbox"
apiVersion: v1
kind: Pod
metadata:
  name: korenet-toolbox
  namespace: default
spec:
  containers:
  - name: toolbox
    image: curlimages/curl:latest
    command: ["sleep", "3600"]
  restartPolicy: Never
EOF

# Wait for toolbox
echo "Waiting for toolbox pod..."
sleep 5
kubectl get pod korenet-toolbox 2>/dev/null || echo "Toolbox pod not ready"

