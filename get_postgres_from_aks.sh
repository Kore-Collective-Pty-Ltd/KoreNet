#!/bin/bash
# RETIRED (PostgreSQL): pre-consolidation ops tool. KoreNetProd (Azure SQL) is authoritative.
echo "RETIRED: PostgreSQL-era tool - provenance only, cannot run." >&2
exit 1
set -e

echo "=== Getting PostgreSQL Credentials from AKS Cluster ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Try different clusters to find where PostgreSQL is running
echo ""
echo "=== Checking AKS clusters for PostgreSQL ==="

# Try the main cluster first
for cluster in "akskoreneet" "akskoreneet-australiaeast"; do
    echo ""
    echo "Checking cluster: $cluster in korenetprod..."
    az aks get-credentials --resource-group korenetprod --name "$cluster" --overwrite-existing 2>/dev/null || continue

    echo "Namespaces:"
    kubectl get ns 2>/dev/null | head -10 || continue

    echo ""
    echo "Looking for PostgreSQL pods..."
    kubectl get pods --all-namespaces 2>/dev/null | grep -i postgres || echo "No postgres pods found"

    echo ""
    echo "Looking for PostgreSQL services..."
    kubectl get svc --all-namespaces 2>/dev/null | grep -i postgres || echo "No postgres services found"

    echo ""
    echo "Looking for secrets with postgres..."
    kubectl get secrets --all-namespaces 2>/dev/null | grep -i postgres || echo "No postgres secrets found"

    echo ""
    echo "Looking for korenet-secrets..."
    kubectl get secret korenet-secrets -n default -o yaml 2>/dev/null | head -30 || echo "No korenet-secrets in default namespace"

    echo ""
    echo "Looking for korenet-enterprise-postgresql secret..."
    kubectl get secret korenet-enterprise-postgresql -n default -o yaml 2>/dev/null | head -30 || echo "No korenet-enterprise-postgresql secret"

    # If we found something, try to get the password
    if kubectl get secret korenet-secrets -n default 2>/dev/null; then
        echo ""
        echo "Extracting postgres-password from korenet-secrets..."
        kubectl get secret korenet-secrets -n default -o jsonpath='{.data.postgres-password}' 2>/dev/null | base64 -d && echo ""
    fi
done

echo ""
echo "=== Also checking Key Vault for more secrets ==="
az keyvault secret list --vault-name koreconfigsa --query "[?contains(name, 'postgres') || contains(name, 'Postgres') || contains(name, 'POSTGRES')].[name]" -o tsv 2>/dev/null
