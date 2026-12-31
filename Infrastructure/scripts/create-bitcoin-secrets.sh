#!/bin/bash


set -e

NAMESPACE=${NAMESPACE:-default}
CLUSTER_NAME=${CLUSTER_NAME:-akskoreneet}
RESOURCE_GROUP=${RESOURCE_GROUP:-korenetprod}

echo "Creating Bitcoin service secrets for namespace: $NAMESPACE"

echo "Connecting to AKS cluster..."
az aks get-credentials --resource-group $RESOURCE_GROUP --name $CLUSTER_NAME --overwrite-existing

: "${DATABASE_URL:?DATABASE_URL must be set - no default credentials}"

echo "Creating bitcoin-credentials secret..."
kubectl create secret generic bitcoin-credentials \
  --from-literal=rpc-user="${BITCOIN_RPC_USER:-bitcoinrpc}" \
  --from-literal=rpc-password="${BITCOIN_RPC_PASSWORD:-$(openssl rand -base64 32)}" \
  --namespace=$NAMESPACE \
  --dry-run=client -o yaml | kubectl apply -f -

echo "Creating azuresql-credentials secret..."
kubectl create secret generic azuresql-credentials \
  --from-literal=connection-string="${DATABASE_URL:-Server=korenet-sql-san-prod.database.windows.net;Database=KoreNetProd;User ID=korenet;Password=$(openssl rand -base64 16);Encrypt=True}" \
  --namespace=$NAMESPACE \
  --dry-run=client -o yaml | kubectl apply -f -

echo "Creating compliance-secrets secret..."
kubectl create secret generic compliance-secrets \
  --from-literal=chainalysis-api-key="${CHAINALYSIS_API_KEY:-}" \
  --from-literal=elliptic-api-key="${ELLIPTIC_API_KEY:-}" \
  --namespace=$NAMESPACE \
  --dry-run=client -o yaml | kubectl apply -f -

echo "Creating external-api-secrets secret..."
kubectl create secret generic external-api-secrets \
  --from-literal=bitgo-token="${BITGO_ACCESS_TOKEN:-}" \
  --from-literal=blockcypher-token="${BLOCKCYPHER_TOKEN:-}" \
  --from-literal=fireblocks-api-key="${FIREBLOCKS_API_KEY:-}" \
  --namespace=$NAMESPACE \
  --dry-run=client -o yaml | kubectl apply -f -

echo "Creating bitcoin-service-secrets secret..."
kubectl create secret generic bitcoin-service-secrets \
  --from-literal=jwt-secret="${JWT_SECRET:-$(openssl rand -base64 64)}" \
  --namespace=$NAMESPACE \
  --dry-run=client -o yaml | kubectl apply -f -

echo "All Bitcoin service secrets created successfully!"
echo ""
echo "To verify secrets were created:"
echo "kubectl get secrets -n $NAMESPACE | grep -E '(bitcoin-credentials|compliance-secrets|external-api-secrets|bitcoin-service-secrets)'"
echo ""
echo "To update secrets with real API keys, use:"
echo "kubectl patch secret compliance-secrets -n $NAMESPACE --type='json' -p='[{\"op\": \"replace\", \"path\": \"/data/chainalysis-api-key\", \"value\":\"$(echo -n 'YOUR_API_KEY' | base64)\"}]'"
