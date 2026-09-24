

\echo '========================================='
\echo 'KoreNet Transaction Realignment Diagnostics'
\echo '========================================='
\echo ''

\echo '1. Settlement Transactions - Status Distribution (Last 180 days)'
\echo '-----------------------------------------------------------------'

SELECT 
    status,
    COUNT(*) AS transaction_count,
    SUM(amount) AS total_amount,
    currency,
    COUNT(CASE WHEN gl_posted = false THEN 1 END) AS unposted_count,
    COUNT(CASE WHEN last_error IS NOT NULL THEN 1 END) AS error_count
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days'
GROUP BY status, currency
ORDER BY transaction_count DESC;

\echo ''

\echo '2. Settlement Transactions - Realignment Candidates'
\echo '----------------------------------------------------'
\echo 'Transactions that are NOT settled/posted and need attention'
\echo ''

SELECT 
    id,
    payment_id,
    status,
    amount,
    currency,
    vault_id,
    customer_name,
    bank_name,
    bank_swift,
    uetr,
    settlement_reference,
    gl_posted,
    gl_account,
    created_at,
    settled_at,
    posted_at,
    reconciled_at,
    last_error,
    retry_count
FROM settlement_transactions
WHERE (
    status NOT IN ('SETTLED', 'COMPLETED', 'POSTED', 'RECONCILED')
    OR 
    (status = 'SETTLED' AND gl_posted = false)
    OR
    last_error IS NOT NULL
)
AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 200;

\echo ''

\echo '3. Settlement Transactions - Missing GL Account Mapping'
\echo '--------------------------------------------------------'

SELECT 
    st.id,
    st.payment_id,
    st.status,
    st.amount,
    st.currency,
    st.vault_id,
    st.gl_account,
    st.account_number,
    st.branch_code,
    st.bank_swift,
    st.created_at,
    v.VaultName AS vault_name,
    v.VaultType AS vault_type,
    v.Jurisdiction AS jurisdiction
FROM settlement_transactions st
LEFT JOIN "Vaults" v ON v."Id" = st.vault_id
WHERE (
    st.gl_account IS NULL 
    OR st.gl_account = ''
)
AND st.status NOT IN ('SETTLED', 'COMPLETED', 'POSTED', 'RECONCILED')
AND st.created_at >= NOW() - INTERVAL '180 days'
ORDER BY st.created_at DESC
LIMIT 200;

\echo ''

\echo '4. Staged Transactions - State Distribution'
\echo '--------------------------------------------'

SELECT 
    "State",
    CASE 
        WHEN "State" = 0 THEN 'Prepared'
        WHEN "State" = 1 THEN 'Committed'
        WHEN "State" = 2 THEN 'Aborted'
        ELSE 'Unknown'
    END AS state_name,
    COUNT(*) AS transaction_count,
    SUM("Amount") AS total_amount,
    "Currency"
FROM "StagedTransactions"
WHERE "PreparedAt" >= NOW() - INTERVAL '180 days'
GROUP BY "State", "Currency"
ORDER BY transaction_count DESC;

\echo ''

\echo '5. Staged Transactions - Stuck in Prepared State'
\echo '-------------------------------------------------'
\echo 'Transactions prepared but never committed or aborted'
\echo ''

SELECT 
    "Id",
    "VaultId",
    "Type",
    "Amount",
    "Currency",
    "State",
    "PreparedAt",
    "ExpiresAt",
    "PreparedBy",
    CASE 
        WHEN "ExpiresAt" < NOW() THEN 'EXPIRED'
        WHEN "ExpiresAt" IS NULL THEN 'NO_EXPIRY'
        ELSE 'ACTIVE'
    END AS expiry_status
FROM "StagedTransactions"
WHERE "State" = 0  -- Prepared
AND "PreparedAt" >= NOW() - INTERVAL '180 days'
ORDER BY "PreparedAt" DESC
LIMIT 200;

\echo ''

\echo '6. Card Transactions - Settlement Status Distribution'
\echo '------------------------------------------------------'

SELECT 
    settlement_status,
    transaction_status,
    COUNT(*) AS transaction_count,
    SUM(amount) AS total_amount,
    currency
FROM card_transactions
WHERE created_at >= NOW() - INTERVAL '180 days'
GROUP BY settlement_status, transaction_status, currency
ORDER BY transaction_count DESC;

\echo ''

\echo '7. Card Transactions - Pending Settlement'
\echo '------------------------------------------'

SELECT 
    id,
    card_id,
    vault_id,
    transaction_type,
    amount,
    currency,
    settlement_type,
    settlement_id,
    settlement_status,
    transaction_status,
    reference,
    merchant_name,
    aml_check_passed,
    sanctions_check_passed,
    kyc_verification_passed,
    created_at,
    settled_at
FROM card_transactions
WHERE settlement_status IN ('PENDING', 'FAILED', NULL)
AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 200;

\echo ''

\echo '8. Vault Reconciliation - Balance Check'
\echo '----------------------------------------'
\echo 'Comparing vault balances with transaction totals'
\echo ''

WITH vault_transactions AS (
    SELECT 
        vault_id,
        currency,
        SUM(CASE WHEN status IN ('SETTLED', 'COMPLETED', 'POSTED') THEN amount ELSE 0 END) AS settled_total,
        SUM(CASE WHEN status NOT IN ('SETTLED', 'COMPLETED', 'POSTED') THEN amount ELSE 0 END) AS pending_total,
        COUNT(*) AS transaction_count
    FROM settlement_transactions
    WHERE vault_id IS NOT NULL
    AND created_at >= NOW() - INTERVAL '180 days'
    GROUP BY vault_id, currency
)
SELECT 
    v."Id" AS vault_id,
    v."VaultName" AS vault_name,
    v."Balance" AS current_balance,
    v."Currency" AS vault_currency,
    COALESCE(vt.settled_total, 0) AS settled_transactions_total,
    COALESCE(vt.pending_total, 0) AS pending_transactions_total,
    COALESCE(vt.transaction_count, 0) AS transaction_count,
    v."Balance" - COALESCE(vt.settled_total, 0) AS balance_difference
FROM "Vaults" v
LEFT JOIN vault_transactions vt ON v."Id" = vt.vault_id AND v."Currency" = vt.currency
WHERE v."Balance" > 0
ORDER BY ABS(v."Balance" - COALESCE(vt.settled_total, 0)) DESC
LIMIT 100;

\echo ''

\echo '9. Error Analysis - Most Common Error Patterns'
\echo '-----------------------------------------------'

SELECT 
    SUBSTRING(last_error, 1, 100) AS error_pattern,
    COUNT(*) AS occurrence_count,
    AVG(retry_count) AS avg_retry_count,
    MIN(created_at) AS first_occurrence,
    MAX(created_at) AS last_occurrence
FROM settlement_transactions
WHERE last_error IS NOT NULL
AND created_at >= NOW() - INTERVAL '180 days'
GROUP BY SUBSTRING(last_error, 1, 100)
ORDER BY occurrence_count DESC
LIMIT 20;

\echo ''

\echo '10. Summary Statistics'
\echo '----------------------'

SELECT 
    'Settlement Transactions' AS table_name,
    COUNT(*) AS total_records,
    COUNT(CASE WHEN status IN ('SETTLED', 'COMPLETED', 'POSTED', 'RECONCILED') THEN 1 END) AS completed_count,
    COUNT(CASE WHEN status NOT IN ('SETTLED', 'COMPLETED', 'POSTED', 'RECONCILED') THEN 1 END) AS pending_count,
    COUNT(CASE WHEN last_error IS NOT NULL THEN 1 END) AS error_count,
    COUNT(CASE WHEN gl_posted = false THEN 1 END) AS unposted_count
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days'

UNION ALL

SELECT 
    'Staged Transactions' AS table_name,
    COUNT(*) AS total_records,
    COUNT(CASE WHEN "State" = 1 THEN 1 END) AS completed_count,
    COUNT(CASE WHEN "State" = 0 THEN 1 END) AS pending_count,
    COUNT(CASE WHEN "State" = 2 THEN 1 END) AS error_count,
    0 AS unposted_count
FROM "StagedTransactions"
WHERE "PreparedAt" >= NOW() - INTERVAL '180 days'

UNION ALL

SELECT 
    'Card Transactions' AS table_name,
    COUNT(*) AS total_records,
    COUNT(CASE WHEN settlement_status = 'SETTLED' THEN 1 END) AS completed_count,
    COUNT(CASE WHEN settlement_status IN ('PENDING', NULL) THEN 1 END) AS pending_count,
    COUNT(CASE WHEN settlement_status = 'FAILED' THEN 1 END) AS error_count,
    0 AS unposted_count
FROM card_transactions
WHERE created_at >= NOW() - INTERVAL '180 days';

\echo ''
\echo '========================================='
\echo 'Diagnostic queries completed'
\echo '========================================='
