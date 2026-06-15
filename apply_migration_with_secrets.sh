#!/bin/bash
set -e

echo "=== Applying Migration with Kubernetes Secrets ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get credentials for akskoreneet
echo ""
echo "Getting credentials for akskoreneet..."
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --admin

# Find PostgreSQL secrets
echo ""
echo "=== Finding PostgreSQL Secrets ==="
kubectl get secrets -n default | grep -i postgres || true
kubectl get secrets -n korenet | grep -i postgres || true
kubectl get secrets -n korenet-prod | grep -i postgres || true

# Try to get password from various secret names
echo ""
echo "=== Extracting PostgreSQL Password ==="

# Try korenet-enterprise-postgresql
PG_PASSWORD=""
for SECRET_NAME in "korenet-enterprise-postgresql" "korenet-postgresql" "korenet-secrets" "postgresql" "postgres"; do
    for NS in "default" "korenet" "korenet-prod"; do
        for KEY in "postgres-password" "password" "postgres-user-password" "postgresql-password"; do
            PASS=$(kubectl get secret "$SECRET_NAME" -n "$NS" -o jsonpath="{.data.$KEY}" 2>/dev/null | base64 -d 2>/dev/null || echo "")
            if [ -n "$PASS" ]; then
                echo "Found password in $NS/$SECRET_NAME ($KEY): length=${#PASS}"
                PG_PASSWORD="$PASS"
                break 3
            fi
        done
    done
done

if [ -z "$PG_PASSWORD" ]; then
    echo "Could not find password in secrets, listing all secret keys..."
    kubectl get secret korenet-postgresql -n default -o json 2>/dev/null | jq '.data | keys' || true
fi

# Try to exec into PostgreSQL pod with password
echo ""
echo "=== Applying Migration ==="

# First check if we can connect without password (peer auth)
echo "Trying peer authentication..."
kubectl exec -n default korenet-postgresql-0 -- psql -U postgres -c "SELECT 1" 2>&1 || true

# Try with PGPASSWORD
if [ -n "$PG_PASSWORD" ]; then
    echo ""
    echo "Trying with extracted password..."
    kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet_fabric -c 'SELECT 1'" 2>&1 || true
fi

# Try using the postgres user's default database first
echo ""
echo "Listing databases..."
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -c '\\l'" 2>&1 || true

# Check environment variables in the pod
echo ""
echo "Checking pod environment for password..."
kubectl exec -n default korenet-postgresql-0 -- env | grep -i postgres || true

# Try to read the password from the pod's mounted secrets
echo ""
echo "Checking mounted secrets in pod..."
kubectl exec -n default korenet-postgresql-0 -- cat /opt/bitnami/postgresql/secrets/postgresql-password 2>/dev/null || true
kubectl exec -n default korenet-postgresql-0 -- ls -la /opt/bitnami/postgresql/secrets/ 2>/dev/null || true
kubectl exec -n default korenet-postgresql-0 -- ls -la /run/secrets/ 2>/dev/null || true

