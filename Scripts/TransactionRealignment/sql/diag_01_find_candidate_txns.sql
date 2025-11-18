
SELECT 
    status,
    COUNT(*) AS cnt,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS percentage
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days'
GROUP BY status
ORDER BY cnt DESC;

SELECT 
    id,
    payment_id AS external_id,
    status,
    amount,
    currency,
    vault_id AS account_id,
    created_at,
    last_error,
    retry_count,
    gl_posted,
    gl_account
FROM settlement_transactions
WHERE status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 200;

SELECT 
    t.id,
    t.payment_id AS external_id,
    t.status,
    t.last_error,
    t.gl_account,
    t.vault_id,
    t.amount,
    t.currency,
    t.created_at,
    t.retry_count
FROM settlement_transactions t
WHERE (
    t.last_error IS NOT NULL 
    OR t.gl_account IS NULL 
    OR t.gl_account = ''
)
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days'
ORDER BY t.created_at DESC
LIMIT 200;

SELECT 
    id,
    vault_id,
    type,
    amount,
    currency,
    state,
    prepared_at,
    expires_at,
    prepared_by
FROM "StagedTransactions"
WHERE state != 1  -- Not Committed (0=Prepared, 2=Aborted)
  AND prepared_at >= NOW() - INTERVAL '180 days'
ORDER BY prepared_at DESC
LIMIT 200;

SELECT 
    'Settlement Transactions' AS table_name,
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE status IN ('posted', 'completed', 'settled')) AS successful,
    COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS pending_or_failed,
    COUNT(*) FILTER (WHERE last_error IS NOT NULL) AS with_errors,
    COUNT(*) FILTER (WHERE gl_account IS NULL OR gl_account = '') AS missing_gl_mapping,
    COUNT(*) FILTER (WHERE gl_posted = false) AS not_gl_posted
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days'

UNION ALL

SELECT 
    'Staged Transactions' AS table_name,
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE state = 1) AS successful,
    COUNT(*) FILTER (WHERE state != 1) AS pending_or_failed,
    0 AS with_errors,
    0 AS missing_gl_mapping,
    0 AS not_gl_posted
FROM "StagedTransactions"
WHERE prepared_at >= NOW() - INTERVAL '180 days';

SELECT 
    vault_id,
    COUNT(*) AS total_txns,
    COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS pending_or_failed,
    SUM(amount) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS pending_amount,
    currency
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days'
  AND status NOT IN ('posted', 'completed', 'settled')
GROUP BY vault_id, currency
ORDER BY pending_or_failed DESC
LIMIT 20;

SELECT 
    id,
    payment_id,
    status,
    last_error,
    retry_count,
    created_at,
    amount,
    currency
FROM settlement_transactions
WHERE last_error IS NOT NULL
  AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 50;
