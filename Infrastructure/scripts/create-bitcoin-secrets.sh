#!/bin/bash


set -e

NAMESPACE=${NAMESPACE:-default}
CLUSTER_NAME=${CLUSTER_NAME:-akskoreneet}
RESOURCE_GROUP=${RESOURCE_GROUP:-korenetprod}

echo "Creating Bitcoin service secrets for namespace: $NAMESPACE"

echo "Connecting to AKS cluster..."
az aks get-credentials --resource-group $RESOURCE_GROUP --name $CLUSTER_NAME --overwrite-existing

echo "Creating bitcoin-credentials secret..."
kubectl create secret generic bitcoin-credentials \
  --from-literal=rpc-user="${BITCOIN_RPC_USER:-bitcoinrpc}" \
  --from-literal=rpc-password="${BITCOIN_RPC_PASSWORD:-$(openssl rand -base64 32)}" \
  --namespace=$NAMESPACE \
  --dry-run=client -o yaml | kubectl apply -f -

# Database: Azure SQL (PostgreSQL retired). The secret name postgresql-credentials is kept
# only because the bitcoin-service helm chart and deploy workflow reference it by name.
# No connection string is fabricated: DATABASE_URL must be supplied from Key Vault.
echo "Creating postgresql-credentials secret (bitcoin-service Azure SQL connection string)..."
: "${DATABASE_URL:?DATABASE_URL must be set to the bitcoin-service Azure SQL connection string (from Key Vault); no default is generated}"
kubectl create secret generic postgresql-credentials \
  --from-literal=connection-string="${DATABASE_URL}" \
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
