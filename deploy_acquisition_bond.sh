#!/bin/bash

set -e

echo "=========================================="
echo "KoreNet Acquisition Surety Bond Deployment"
echo "Version: 7.7.7"
echo "=========================================="

RESOURCE_GROUP="korenetprod"
AKS_CLUSTER="akskoreneet"
ACR_NAME="korenetsacr"
KEY_VAULT="koreconfigsa"
NAMESPACE="default"
IMAGE_TAG="7.7.7"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_status "Authenticating to Azure..."
if ! az account show &>/dev/null; then
    print_error "Not logged in to Azure. Please run 'az login' first."
    exit 1
fi

print_status "Getting AKS credentials..."
az aks get-credentials -g $RESOURCE_GROUP -n $AKS_CLUSTER --overwrite-existing

print_status "Logging in to Azure Container Registry..."
az acr login --name $ACR_NAME

print_status "Deploying Azure infrastructure with Bicep..."
az deployment group create \
    --resource-group $RESOURCE_GROUP \
    --template-file Infrastructure/bicep/acquisition-bond-infrastructure.bicep \
    --parameters location=australiaeast \
    --parameters environment=production

print_status "Building Docker image for acquisition bond service..."
docker build \
    -f KoreNet.API/Dockerfile.AcquisitionBond \
    -t $ACR_NAME.azurecr.io/acquisition-bond:$IMAGE_TAG \
    -t $ACR_NAME.azurecr.io/acquisition-bond:latest \
    .

print_status "Pushing Docker image to ACR..."
docker push $ACR_NAME.azurecr.io/acquisition-bond:$IMAGE_TAG
docker push $ACR_NAME.azurecr.io/acquisition-bond:latest

print_status "Updating Helm dependencies..."
cd Infrastructure/helm/korenet-umbrella
helm dependency update

print_status "Deploying acquisition bond service with Helm..."
helm upgrade --install acquisition-bond \
    ./charts/acquisition-bond \
    --namespace $NAMESPACE \
    --create-namespace \
    --set image.tag=$IMAGE_TAG \
    --set secrets.keyVaultName=$KEY_VAULT \
    --wait \
    --timeout 10m

print_status "Verifying deployment..."
kubectl wait --for=condition=ready pod \
    -l app.kubernetes.io/name=acquisition-bond \
    -n $NAMESPACE \
    --timeout=300s

print_status "Getting service endpoints..."
echo ""
echo "=========================================="
echo "Deployment Complete!"
echo "=========================================="
echo ""
echo "Service Endpoints:"
kubectl get ingress -n $NAMESPACE -l app.kubernetes.io/name=acquisition-bond
echo ""
echo "Pods:"
kubectl get pods -n $NAMESPACE -l app.kubernetes.io/name=acquisition-bond
echo ""
echo "Services:"
kubectl get svc -n $NAMESPACE -l app.kubernetes.io/name=acquisition-bond
echo ""

print_status "Access Information:"
echo "  - REST API: https://acquisition-bond.korenet.cloud"
echo "  - gRPC API: https://acquisition-bond-grpc.korenet.cloud"
echo "  - Alternative: https://bonds.korenet.cloud/acquisition"
echo ""
echo "API Endpoints:"
echo "  - POST /api/v1/acquisition-bond/create"
echo "  - POST /api/v1/acquisition-bond/{bondId}/claim"
echo "  - GET  /api/v1/acquisition-bond/{bondId}/status"
echo "  - GET  /api/v1/acquisition-bond/{bondId}/certificate/pdf"
echo "  - GET  /api/v1/acquisition-bond/{bondId}/lloyds-policy/pdf"
echo "  - GET  /api/v1/acquisition-bond/{bondId}/comprehensive-documentation/pdf"
echo ""

print_status "Deployment completed successfully!"
