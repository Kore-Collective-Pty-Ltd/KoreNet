-- 08-vault-ledger-recon-korenet.sql
-- Vault Balance vs Ledger & Transaction Reconciliation Queries for KoreNet
-- Adapted for actual KoreNet production schema (korenet database)
-- Last verified: 2025-12-07
-- Updated: 2025-12-07 - Added vault_id and reconciled_at columns via migration
-- 
-- Production Tables:
--   - "Vaults" (VaultRecord entity) - Primary vault storage
--   - settlement_transactions - Settlement records (now has vault_id column)
--   - card_transactions - Card transaction records (has vault_id)
--   - "StagedTransactions" - Staged/pending transactions (uses FromVaultId/ToVaultId)
--   - vault_forced_credits - Forced credit operations (has vault_id)
--   - audit_visibility_repairs - Audit repair records
--
-- SCHEMA NOTES:
--   - settlement_transactions now has vault_id column (added via 20251207024800_AddMissingSettlementColumns)
--   - StagedTransactions uses "FromVaultId" and "ToVaultId" for transfer semantics
--   - Table names are case-sensitive: "Vaults", "StagedTransactions" (quoted)

-- ============================================================================
-- QUERY 1: Settlement Transactions Reconciliation
-- Compares vault balance against settled GL-posted settlement transactions
-- ============================================================================
SELECT
    v."Id" AS vault_id,
    v."VaultName" AS vault_name,
    v."Currency" AS currency,
    v."Balance" AS current_balance,
    COALESCE(SUM(st.amount), 0) AS sum_of_settlements,
    (v."Balance" - COALESCE(SUM(st.amount), 0)) AS difference,
    COUNT(st.id) AS transaction_count
FROM "Vaults" v
LEFT JOIN settlement_transactions st 
    ON st.vault_id = v."Id"
    AND st.created_at >= NOW() - INTERVAL '365 days'
    AND st.status = 'SETTLED'
    AND st.gl_posted = true
GROUP BY v."Id", v."VaultName", v."Currency", v."Balance"
HAVING ABS(v."Balance" - COALESCE(SUM(st.amount), 0)) > 0.01
ORDER BY ABS(v."Balance" - COALESCE(SUM(st.amount), 0)) DESC;

-- ============================================================================
-- QUERY 2: Comprehensive Multi-Source Transaction Reconciliation
-- Aggregates all transaction types: settlements, staged, card transactions
-- ============================================================================
WITH all_transactions AS (
    -- Settlement transactions (settled and GL posted)
    SELECT 
        vault_id, 
        amount, 
        currency, 
        'SETTLEMENT' AS source,
        created_at AS transaction_date
    FROM settlement_transactions 
    WHERE status = 'SETTLED' 
      AND gl_posted = true
      AND created_at >= NOW() - INTERVAL '365 days'
    
    UNION ALL
    
    -- Staged transactions (committed only)
    SELECT 
        "VaultId" AS vault_id, 
        "Amount" AS amount, 
        "Currency" AS currency, 
        'STAGED' AS source,
        "PreparedAt" AS transaction_date
    FROM "StagedTransactions" 
    WHERE "State" = 1  -- Committed
      AND "PreparedAt" >= NOW() - INTERVAL '365 days'
    
    UNION ALL
    
    -- Card transactions (settled)
    SELECT 
        vault_id, 
        "Amount" AS amount, 
        currency, 
        'CARD' AS source,
        "CreatedAt" AS transaction_date
    FROM "CardTransactions" 
    WHERE settlement_status = 'SETTLED'
      AND "CreatedAt" >= NOW() - INTERVAL '365 days'
)
SELECT
    v."Id" AS vault_id,
    v."VaultName" AS vault_name,
    v."Currency" AS currency,
    v."Balance" AS current_balance,
    COALESCE(SUM(t.amount), 0) AS sum_of_transactions,
    (v."Balance" - COALESCE(SUM(t.amount), 0)) AS difference,
    COUNT(t.amount) AS transaction_count,
    STRING_AGG(DISTINCT t.source, ', ') AS transaction_sources
FROM "Vaults" v
LEFT JOIN all_transactions t 
    ON t.vault_id = v."Id" 
    AND t.currency = v."Currency"
GROUP BY v."Id", v."VaultName", v."Currency", v."Balance"
HAVING ABS(v."Balance" - COALESCE(SUM(t.amount), 0)) > 0.01
ORDER BY ABS(v."Balance" - COALESCE(SUM(t.amount), 0)) DESC;

-- ============================================================================
-- QUERY 3: KoreID Anchor-Based Reconciliation
-- Reconciles vault balances against anchored transaction amounts
-- ============================================================================
SELECT
    v."Id" AS vault_id,
    v."VaultName" AS vault_name,
    v."Currency" AS currency,
    v."Balance" AS current_balance,
    COALESCE(SUM(ka.amount), 0) AS anchored_amount,
    (v."Balance" - COALESCE(SUM(ka.amount), 0)) AS difference,
    COUNT(ka.id) AS anchor_count
FROM "Vaults" v
LEFT JOIN kore_id_anchors ka 
    ON ka.vault_id = v."Id"
    AND ka.anchor_status = 'ACTIVE'
    AND ka.created_at >= NOW() - INTERVAL '365 days'
GROUP BY v."Id", v."VaultName", v."Currency", v."Balance"
HAVING ABS(v."Balance" - COALESCE(SUM(ka.amount), 0)) > 0.01
ORDER BY ABS(v."Balance" - COALESCE(SUM(ka.amount), 0)) DESC;

-- ============================================================================
-- QUERY 4: Forced Credit Reconciliation
-- Reconciles vault balances against forced credit operations
-- ============================================================================
SELECT
    v."Id" AS vault_id,
    v."VaultName" AS vault_name,
    v."Currency" AS currency,
    v."Balance" AS current_balance,
    COALESCE(SUM(fc."Amount"), 0) AS forced_credit_total,
    (v."Balance" - COALESCE(SUM(fc."Amount"), 0)) AS difference,
    COUNT(fc."Id") AS forced_credit_count
FROM "Vaults" v
LEFT JOIN "VaultForcedCredits" fc 
    ON fc."VaultId" = v."Id"
    AND fc."Status" = 'COMPLETED'
    AND fc."CreatedAt" >= NOW() - INTERVAL '365 days'
GROUP BY v."Id", v."VaultName", v."Currency", v."Balance"
HAVING ABS(v."Balance" - COALESCE(SUM(fc."Amount"), 0)) > 0.01
ORDER BY ABS(v."Balance" - COALESCE(SUM(fc."Amount"), 0)) DESC;

-- ============================================================================
-- QUERY 5: Full Vault Balance Summary (No Mismatch Filter)
-- Shows all vaults with their transaction summaries
-- ============================================================================
SELECT
    v."Id" AS vault_id,
    v."VaultName" AS vault_name,
    v."Currency" AS currency,
    v."VaultType" AS vault_type,
    v."Balance" AS current_balance,
    v."IsLocked" AS is_locked,
    v."CreatedAt" AS created_at,
    v."LastModified" AS last_modified,
    (SELECT COUNT(*) FROM settlement_transactions st WHERE st.vault_id = v."Id") AS settlement_count,
    (SELECT COALESCE(SUM(amount), 0) FROM settlement_transactions st WHERE st.vault_id = v."Id" AND st.status = 'SETTLED') AS settled_amount,
    (SELECT COUNT(*) FROM kore_id_anchors ka WHERE ka.vault_id = v."Id" AND ka.anchor_status = 'ACTIVE') AS active_anchors
FROM "Vaults" v
WHERE v."Balance" > 0
ORDER BY v."Balance" DESC;

-- ============================================================================
-- QUERY 6: Transaction Source Breakdown by Vault
-- Detailed breakdown of transaction sources per vault
-- ============================================================================
SELECT
    v."Id" AS vault_id,
    v."VaultName" AS vault_name,
    v."Currency" AS currency,
    v."Balance" AS current_balance,
    COALESCE((SELECT SUM(amount) FROM settlement_transactions WHERE vault_id = v."Id" AND status = 'SETTLED'), 0) AS settlements,
    COALESCE((SELECT SUM("Amount") FROM "StagedTransactions" WHERE "VaultId" = v."Id" AND "State" = 1), 0) AS staged,
    COALESCE((SELECT SUM("Amount") FROM "CardTransactions" WHERE vault_id = v."Id" AND settlement_status = 'SETTLED'), 0) AS card_txns,
    COALESCE((SELECT SUM(amount) FROM kore_id_anchors WHERE vault_id = v."Id" AND anchor_status = 'ACTIVE'), 0) AS anchored
FROM "Vaults" v
WHERE v."Balance" > 0
ORDER BY v."Balance" DESC;

-- ============================================================================
-- QUERY 7: Pending/Unreconciled Transactions
-- Shows transactions that haven't been reconciled or are pending
-- ============================================================================
SELECT
    'SETTLEMENT' AS source,
    st.id AS transaction_id,
    st.vault_id,
    st.amount,
    st.currency,
    st.status,
    st.gl_posted,
    st.created_at,
    st.reconciled_at
FROM settlement_transactions st
WHERE st.reconciled_at IS NULL
  AND st.created_at >= NOW() - INTERVAL '365 days'

UNION ALL

SELECT
    'STAGED' AS source,
    "Id"::text AS transaction_id,
    "VaultId" AS vault_id,
    "Amount" AS amount,
    "Currency" AS currency,
    "State"::text AS status,
    false AS gl_posted,
    "PreparedAt" AS created_at,
    NULL AS reconciled_at
FROM "StagedTransactions"
WHERE "State" = 0  -- Prepared but not committed
  AND "PreparedAt" >= NOW() - INTERVAL '365 days'

ORDER BY created_at DESC;

-- ============================================================================
-- QUERY 8: Daily Reconciliation Summary
-- Aggregates reconciliation data by day for trend analysis
-- ============================================================================
SELECT
    DATE(st.created_at) AS transaction_date,
    COUNT(DISTINCT st.vault_id) AS vaults_affected,
    COUNT(*) AS transaction_count,
    SUM(st.amount) AS total_amount,
    SUM(CASE WHEN st.gl_posted THEN st.amount ELSE 0 END) AS posted_amount,
    SUM(CASE WHEN NOT st.gl_posted THEN st.amount ELSE 0 END) AS unposted_amount,
    COUNT(CASE WHEN st.reconciled_at IS NOT NULL THEN 1 END) AS reconciled_count,
    COUNT(CASE WHEN st.reconciled_at IS NULL THEN 1 END) AS unreconciled_count
FROM settlement_transactions st
WHERE st.created_at >= NOW() - INTERVAL '30 days'
GROUP BY DATE(st.created_at)
ORDER BY transaction_date DESC;
