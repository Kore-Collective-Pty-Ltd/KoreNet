#!/bin/bash


set -e

NAMESPACE=${NAMESPACE:-default}
CLUSTER_NAME=${CLUSTER_NAME:-akskoreneet}
RESOURCE_GROUP=${RESOURCE_GROUP:-korenetprod}
REGISTRY=${REGISTRY:-korenetsacr.azurecr.io}
IMAGE_TAG=${IMAGE_TAG:-1.0.0}

echo "🚀 Deploying Bitcoin Service to Production"
echo "Cluster: $CLUSTER_NAME"
echo "Resource Group: $RESOURCE_GROUP"
echo "Namespace: $NAMESPACE"
echo "Image Tag: $IMAGE_TAG"
echo ""

cd "$(dirname "$0")/../.."

echo "📡 Connecting to AKS cluster..."
az aks get-credentials --resource-group $RESOURCE_GROUP --name $CLUSTER_NAME --overwrite-existing

echo "📈 Checking AKS cluster capacity..."
NODE_COUNT=$(kubectl get nodes --no-headers | wc -l)
echo "Current node count: $NODE_COUNT"

if [ "$NODE_COUNT" -lt 3 ]; then
  echo "⚠️  Scaling AKS cluster to minimum 3 nodes for blockchain workload..."
  az aks scale --resource-group $RESOURCE_GROUP --name $CLUSTER_NAME --node-count 3
  echo "✅ AKS cluster scaled successfully"
fi

echo "🔐 Logging into Azure Container Registry..."
az acr login --name korenetsacr

echo "🏗️  Building Bitcoin service Docker image..."
cd BitcoinService.Module
docker build -t $REGISTRY/bitcoin-service:$IMAGE_TAG .
docker push $REGISTRY/bitcoin-service:$IMAGE_TAG
echo "✅ Bitcoin service image built and pushed"

cd ..

echo "🔑 Creating Kubernetes secrets..."
export NAMESPACE=$NAMESPACE
./Infrastructure/scripts/create-bitcoin-secrets.sh

echo "🗄️  Initializing Bitcoin service database..."
cd BitcoinService.Module
npm run init-db
cd ..

echo "⚙️  Deploying Bitcoin service via Helm..."
helm dependency update ./Infrastructure/helm/korenet-umbrella
helm upgrade --install korenet-umbrella ./Infrastructure/helm/korenet-umbrella \
  --namespace $NAMESPACE \
  --values ./Infrastructure/helm/prod-values-akskoreneet.yaml \
  --set bitcoin-service.enabled=true \
  --set bitcoin-service.image.tag=$IMAGE_TAG \
  --set bitcoin-service.replicaCount=2 \
  --timeout 15m \
  --wait

echo "✅ Bitcoin service deployed successfully"

echo "⏳ Waiting for Bitcoin service to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment/korenet-umbrella-bitcoin-service -n $NAMESPACE

echo "📊 Checking Bitcoin service pod status..."
kubectl get pods -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE

echo "🏥 Testing Bitcoin service health endpoint..."
INGRESS_IP=$(kubectl get ingress korenet-umbrella-bitcoin-service -n $NAMESPACE -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
if [ -n "$INGRESS_IP" ]; then
  echo "Ingress IP: $INGRESS_IP"
  echo "Testing health endpoint..."
  curl -f "http://$INGRESS_IP/health" || echo "⚠️  Health check failed - service may still be starting"
else
  echo "⚠️  Ingress IP not yet available"
fi

echo ""
echo "🎉 Bitcoin Service Deployment Complete!"
echo ""
echo "Service endpoints:"
echo "- Health: https://btc.korenet.cloud/health"
echo "- Node Status: https://btc.korenet.cloud/btc/node/status"
echo "- API Documentation: https://btc.korenet.cloud/"
echo ""
echo "To check logs:"
echo "kubectl logs -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE -f"
echo ""
echo "To check service status:"
echo "kubectl get all -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE"
