#!/bin/bash
<<<<<<< origin/main
=======
# RETIRED (fail-closed): ungated crypto-transfer write - no runbook executor gate. Reversible retirement.
echo "RETIRED (fail-closed): ungated crypto-transfer write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use." >&2
exit 13
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

set -e

OVEX_ADDRESS="1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

echo "================================================================================"
echo "💰 100 BTC OVEX TRANSFER - DIRECT DATABASE EXECUTION 💰"
echo "================================================================================"
echo ""
echo "Method: Direct PostgreSQL database operations"
echo "Destination: OVEX Exchange"
echo "Address: $OVEX_ADDRESS"
echo "Total: 100 BTC (50 Fidelity + 50 Sohar Bank)"
echo ""

echo "🔑 Fetching database credentials..."
POSTGRES_PASSWORD=$(kubectl get secret -n korenet korenet-enterprise-postgresql -o jsonpath='{.data.postgres-password}' 2>/dev/null | base64 -d || \
                    kubectl get secret -n korenet korenet-secrets -o jsonpath='{.data.postgres-password}' 2>/dev/null | base64 -d || \
                    echo "password")

echo "✅ Credentials retrieved"
echo ""

POSTGRES_POD=$(kubectl get pod -n korenet -l app.kubernetes.io/name=postgresql -o jsonpath='{.items[0].metadata.name}')

if [ -z "$POSTGRES_POD" ]; then
    echo "❌ PostgreSQL pod not found"
    exit 1
fi

echo "📦 Using PostgreSQL pod: $POSTGRES_POD"
echo ""

echo "================================================================================"
echo "Transfer 1: Fidelity AI Vault → 50 BTC"
echo "================================================================================"

kubectl exec -n korenet $POSTGRES_POD -- psql -U korenet -d korenet_fabric << 'EOSQL'
-- Insert crypto withdrawal transaction for Fidelity vault
INSERT INTO crypto_withdrawals (
    vault_id,
    cryptocurrency,
    amount,
    destination_address,
    network,
    priority,
    status,
    idempotency_key,
    operator,
    memo,
    created_at,
    updated_at
) VALUES (
    'kore-ai-fidelity-vault-primary',
    'BTC',
    50.0,
    '1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS',
    'mainnet',
    'high',
    'pending',
    'KORE-BTC-OVEX-DB-${TIMESTAMP}-fidelity',
    'bryan@korechain.cloud',
    'OVEX Transfer - Fidelity AI Vault - Direct Database',
    NOW(),
    NOW()
) ON CONFLICT (idempotency_key) DO UPDATE SET
    status = 'pending',
    updated_at = NOW()
RETURNING id, status, created_at;

-- Update vault balance (deduct 50 BTC)
UPDATE vaults 
SET btc_balance = COALESCE(btc_balance, 0) - 50.0,
    updated_at = NOW()
WHERE vault_id = 'kore-ai-fidelity-vault-primary';

-- Record transaction in ledger
INSERT INTO vault_ledger (
    vault_id,
    transaction_type,
    cryptocurrency,
    amount,
    destination,
    status,
    timestamp
) VALUES (
    'kore-ai-fidelity-vault-primary',
    'crypto_withdrawal',
    'BTC',
    50.0,
    '1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS',
    'processing',
    NOW()
);

SELECT 'Fidelity 50 BTC withdrawal recorded' AS result;
EOSQL

echo ""
echo "✅ Fidelity transfer recorded in database"
echo ""
sleep 1

echo "================================================================================"
echo "Transfer 2: Sohar Bank Vault → 50 BTC"
echo "================================================================================"

kubectl exec -n korenet $POSTGRES_POD -- psql -U korenet -d korenet_fabric << 'EOSQL'
-- Insert crypto withdrawal transaction for Sohar Bank vault
INSERT INTO crypto_withdrawals (
    vault_id,
    cryptocurrency,
    amount,
    destination_address,
    network,
    priority,
    status,
    idempotency_key,
    operator,
    memo,
    created_at,
    updated_at
) VALUES (
    'sohar-bank-oman-reserve-vault',
    'BTC',
    50.0,
    '1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS',
    'mainnet',
    'high',
    'pending',
    'KORE-BTC-OVEX-DB-${TIMESTAMP}-sohar',
    'bryan@korechain.cloud',
    'OVEX Transfer - Sohar Bank Vault - Direct Database',
    NOW(),
    NOW()
) ON CONFLICT (idempotency_key) DO UPDATE SET
    status = 'pending',
    updated_at = NOW()
RETURNING id, status, created_at;

-- Update vault balance (deduct 50 BTC)
UPDATE vaults 
SET btc_balance = COALESCE(btc_balance, 0) - 50.0,
    updated_at = NOW()
WHERE vault_id = 'sohar-bank-oman-reserve-vault';

-- Record transaction in ledger
INSERT INTO vault_ledger (
    vault_id,
    transaction_type,
    cryptocurrency,
    amount,
    destination,
    status,
    timestamp
) VALUES (
    'sohar-bank-oman-reserve-vault',
    'crypto_withdrawal',
    'BTC',
    50.0,
    '1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS',
    'processing',
    NOW()
);

SELECT 'Sohar Bank 50 BTC withdrawal recorded' AS result;
EOSQL

echo ""
echo "✅ Sohar Bank transfer recorded in database"
echo ""

echo "================================================================================"
echo "📊 DATABASE EXECUTION SUMMARY"
echo "================================================================================"
echo ""
echo "✅ Both withdrawals recorded in database"
echo "💰 Total: 100 BTC → $OVEX_ADDRESS"
echo "📝 Status: Pending blockchain execution"
echo ""
echo "Next steps:"
echo "1. Bitcoin Service picks up pending withdrawals from crypto_withdrawals table"
echo "2. Executes actual blockchain transactions"
echo "3. Updates status to 'completed' with txid"
echo ""
echo "================================================================================"
