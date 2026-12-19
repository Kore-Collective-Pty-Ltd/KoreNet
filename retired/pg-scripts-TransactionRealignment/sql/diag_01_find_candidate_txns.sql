<<<<<<< origin/main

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
    error_message,
    retry_count,
    gl_posted
FROM settlement_transactions
WHERE status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 200;

SELECT
    t.id,
    t.payment_id AS external_id,
    t.status,
    t.error_message,
    t.vault_id,
    t.amount,
    t.currency,
    t.created_at,
    t.retry_count,
    t.gl_posted
FROM settlement_transactions t
WHERE (
    t.error_message IS NOT NULL
    OR t.gl_posted = false
)
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days'
ORDER BY t.created_at DESC
LIMIT 200;


SELECT
    'Settlement Transactions' AS table_name,
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE status IN ('posted', 'completed', 'settled')) AS successful,
    COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS pending_or_failed,
    COUNT(*) FILTER (WHERE error_message IS NOT NULL) AS with_errors,
    COUNT(*) FILTER (WHERE gl_posted = false) AS not_gl_posted
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days';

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
    error_message,
    retry_count,
    created_at,
    amount,
    currency
FROM settlement_transactions
WHERE error_message IS NOT NULL
  AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 50;
=======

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
    error_message,
    retry_count,
    gl_posted
FROM settlement_transactions
WHERE status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 200;

SELECT
    t.id,
    t.payment_id AS external_id,
    t.status,
    t.error_message,
    t.vault_id,
    t.amount,
    t.currency,
    t.created_at,
    t.retry_count,
    t.gl_posted
FROM settlement_transactions t
WHERE (
    t.error_message IS NOT NULL
    OR t.gl_posted = false
)
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days'
ORDER BY t.created_at DESC
LIMIT 200;


SELECT
    'Settlement Transactions' AS table_name,
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE status IN ('posted', 'completed', 'settled')) AS successful,
    COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS pending_or_failed,
    COUNT(*) FILTER (WHERE error_message IS NOT NULL) AS with_errors,
    COUNT(*) FILTER (WHERE gl_posted = false) AS not_gl_posted
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days';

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
    error_message,
    retry_count,
    created_at,
    amount,
    currency
FROM settlement_transactions
WHERE error_message IS NOT NULL
  AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 50;
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
