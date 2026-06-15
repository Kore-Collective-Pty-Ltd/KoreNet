#!/bin/bash
# Deploy ULL PostgreSQL schema to Fabric.Data

set -e

echo "Deploying ULL PostgreSQL schema..."

# Get AKS credentials
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing

# Check if fabric-data pod exists
FABRIC_POD=$(kubectl get pods -n default -l app=fabric-data -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)

if [ -z "$FABRIC_POD" ]; then
  echo "Warning: fabric-data pod not found. Schema will be applied during first deployment."
  exit 0
fi

echo "Found fabric-data pod: ${FABRIC_POD}"

# Copy schema file to pod
kubectl cp deploy_ull_schema.sql default/${FABRIC_POD}:/tmp/deploy_ull_schema.sql

# Execute schema
kubectl exec -n default ${FABRIC_POD} -- psql -U korenet -d korenet -f /tmp/deploy_ull_schema.sql

echo "✓ ULL schema deployed successfully"
