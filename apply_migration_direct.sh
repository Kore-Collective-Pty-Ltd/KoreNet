#!/bin/bash
set -e

echo "=== Checking for PostgreSQL secrets in AKS ==="

# Check for korenet-secrets
echo "Looking for korenet-secrets..."
kubectl get secrets --all-namespaces | grep -i korenet || echo "No korenet secrets found"
kubectl get secrets --all-namespaces | grep -i postgres || echo "No postgres secrets found"

# Check for any secrets
echo ""
echo "All secrets in cluster:"
kubectl get secrets --all-namespaces

# Check for any configmaps with database info
echo ""
echo "ConfigMaps:"
kubectl get configmaps --all-namespaces | head -20

# Check for any services
echo ""
echo "Services:"
kubectl get services --all-namespaces
