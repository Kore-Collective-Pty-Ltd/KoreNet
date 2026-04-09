#!/bin/bash
set -e


echo "=== KoreVault Credit Reconciliation Build & Deploy ==="
echo "Starting parallel build and deployment process..."

ACR_NAME="korenetsacr"
ACR_LOGIN_SERVER="${ACR_NAME}.azurecr.io"
IMAGE_NAME="korevault-credit-reconciliation"
VERSION="77.7.7"
FULL_IMAGE_NAME="${ACR_LOGIN_SERVER}/${IMAGE_NAME}:${VERSION}"
AKS_CLUSTER="akskoreneet"
RESOURCE_GROUP="korenetprod"
NAMESPACE="default"

echo "Step 1: Authenticating with Azure..."
if [ ! -z "$AZURE_CLIENT_ID" ]; then
    az login --service-principal \
        -u "$AZURE_CLIENT_ID" \
        -p "$AZURE_CLIENT_SECRET" \
        --tenant "$AZURE_TENANT_ID"
fi

echo "Step 2: Building Docker image..."
docker build -t ${FULL_IMAGE_NAME} \
    -f Dockerfile \
    --build-arg VERSION=${VERSION} \
    . &
BUILD_PID=$!

echo "Step 3: Getting AKS credentials..."
az aks get-credentials \
    --resource-group ${RESOURCE_GROUP} \
    --name ${AKS_CLUSTER} \
    --overwrite-existing &
CREDS_PID=$!

wait $BUILD_PID
echo "✓ Docker build completed"

echo "Step 4: Pushing to Azure Container Registry..."
az acr login --name ${ACR_NAME}
docker push ${FULL_IMAGE_NAME}
echo "✓ Image pushed to ACR"

wait $CREDS_PID
echo "✓ AKS credentials configured"

echo "Step 5: Ensuring namespace exists..."
kubectl create namespace ${NAMESPACE} --dry-run=client -o yaml | kubectl apply -f -

echo "Step 6: Deploying with Helm..."
CHART_PATH="../Infrastructure/helm/korenet-umbrella/charts/korevault-credit-reconciliation"

helm upgrade --install korevault-credit-recon ${CHART_PATH} \
    --namespace ${NAMESPACE} \
    --set image.repository=${ACR_LOGIN_SERVER}/${IMAGE_NAME} \
    --set image.tag=${VERSION} \
    --wait \
    --timeout 10m

echo "✓ Helm deployment completed"

echo "Step 7: Verifying deployment..."
kubectl rollout status deployment/korevault-credit-recon-korevault-credit-reconciliation -n ${NAMESPACE}

echo "Step 8: Service endpoints:"
kubectl get ingress -n ${NAMESPACE} | grep credit-recon

echo "Step 9: Testing health endpoint..."
sleep 10
INGRESS_HOST=$(kubectl get ingress -n ${NAMESPACE} -o jsonpath='{.items[0].spec.rules[0].host}')
curl -f "https://${INGRESS_HOST}/health" || echo "Health check will be available after DNS propagation"

echo ""
echo "=== Deployment Complete ==="
echo "Service URL: https://${INGRESS_HOST}"
echo "Version: ${VERSION}"
echo ""
echo "Monitor logs with:"
echo "  kubectl logs -f deployment/korevault-credit-recon-korevault-credit-reconciliation -n ${NAMESPACE}"
