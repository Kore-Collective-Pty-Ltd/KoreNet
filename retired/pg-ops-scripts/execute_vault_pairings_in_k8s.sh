#!/bin/bash
<<<<<<< origin/main
=======
# RETIRED (fail-closed): ungated vault-pairing write - no runbook executor gate. Reversible retirement.
echo "RETIRED (fail-closed): ungated vault-pairing write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use." >&2
exit 13
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
set -e

echo "=========================================="
echo "Executing Vault Pairing SQL in PostgreSQL"
echo "=========================================="
echo ""

echo "Finding PostgreSQL pod..."
POSTGRES_POD=$(kubectl get pods -n korenet -l app.kubernetes.io/name=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")

if [ -z "$POSTGRES_POD" ]; then
  echo "Trying alternative label..."
  POSTGRES_POD=$(kubectl get pods -n korenet -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
fi

if [ -z "$POSTGRES_POD" ]; then
  echo "Trying to find any pod with 'postgres' in name..."
  POSTGRES_POD=$(kubectl get pods -n korenet -o name 2>/dev/null | grep -i postgres | head -1 | cut -d'/' -f2 || echo "")
fi

if [ -z "$POSTGRES_POD" ]; then
  echo "ERROR: Could not find PostgreSQL pod"
  exit 1
fi

echo "Found PostgreSQL pod: $POSTGRES_POD"
echo ""

echo "Getting PostgreSQL password..."
POSTGRES_PASSWORD=$(kubectl get secret korenet-enterprise-postgresql -n korenet -o jsonpath='{.data.postgres-password}' 2>/dev/null | base64 -d || echo "")

if [ -z "$POSTGRES_PASSWORD" ]; then
  echo "Trying alternative secret name..."
  POSTGRES_PASSWORD=$(kubectl get secret korenet-secrets -n korenet -o jsonpath='{.data.postgres-password}' 2>/dev/null | base64 -d || echo "")
fi

if [ -z "$POSTGRES_PASSWORD" ]; then
  echo "ERROR: Could not get PostgreSQL password"
  exit 1
fi

echo "Got PostgreSQL password"
echo ""

echo "Copying SQL file to PostgreSQL pod..."
kubectl cp Complete_Investec_Deliverables_Final/vault_bank_pairings_insert.sql korenet/$POSTGRES_POD:/tmp/vault_pairings.sql

echo "SQL file copied successfully"
echo ""

echo "Creating BankAccountPairings table if not exists..."
kubectl exec -n korenet $POSTGRES_POD -- psql -U korenet -d korenet_fabric -c "
CREATE TABLE IF NOT EXISTS \"BankAccountPairings\" (
    \"Id\" VARCHAR(34) PRIMARY KEY,
    \"VaultId\" VARCHAR(34) NOT NULL,
    \"BankName\" VARCHAR(255) NOT NULL,
    \"SwiftCode\" VARCHAR(50),
    \"RoutingNumber\" VARCHAR(50),
    \"IBAN\" VARCHAR(50),
    \"AccountNumber\" VARCHAR(50),
    \"AuthorizedSigners\" TEXT,
    \"Jurisdiction\" VARCHAR(50),
    \"IsActive\" BOOLEAN DEFAULT TRUE,
    \"CreatedAt\" TIMESTAMP NOT NULL,
    \"LastModified\" TIMESTAMP NOT NULL,
    \"IsGlobalCollateralAccount\" BOOLEAN DEFAULT FALSE,
    \"IsNostroAccount\" BOOLEAN DEFAULT FALSE,
    \"IsInfinityAccount\" BOOLEAN DEFAULT FALSE,
    \"CollateralAccountType\" VARCHAR(100),
    \"NostroAccountReference\" VARCHAR(100),
    \"EscrowEnabled\" BOOLEAN DEFAULT TRUE,
    \"LedgerSyncEnabled\" BOOLEAN DEFAULT TRUE,
    \"STPEnabled\" BOOLEAN DEFAULT TRUE,
    \"MoneyCreationEnabled\" BOOLEAN DEFAULT TRUE,
    \"GoldCertificatesEnabled\" BOOLEAN DEFAULT TRUE
);
"

echo "Table created/verified"
echo ""

echo "Executing vault pairing INSERT statements..."
kubectl exec -n korenet $POSTGRES_POD -- psql -U korenet -d korenet_fabric -f /tmp/vault_pairings.sql

echo ""
echo "Verifying deployment..."
kubectl exec -n korenet $POSTGRES_POD -- psql -U korenet -d korenet_fabric -c "SELECT COUNT(*) as total_pairings FROM \"BankAccountPairings\";"

echo ""
echo "=========================================="
echo "DEPLOYMENT COMPLETE!"
echo "=========================================="
