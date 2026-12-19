<<<<<<< origin/main

SELECT
    'Recently Processed' AS report_type,
    COUNT(*) AS processed_count,
    SUM(amount) AS total_amount,
    STRING_AGG(DISTINCT currency, ', ') AS currencies
FROM settlement_transactions
WHERE status IN ('posted', 'completed', 'settled')
  AND (posted_at >= NOW() - INTERVAL '60 minutes' OR settled_at >= NOW() - INTERVAL '60 minutes')
  AND created_at >= NOW() - INTERVAL '180 days';

SELECT
    id,
    payment_id AS external_id,
    status,
    gl_posted,
    error_message,
    retry_count,
    amount,
    currency,
    created_at
FROM settlement_transactions
WHERE status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 200;

SELECT
    status,
    COUNT(*) AS remaining_count,
    SUM(amount) AS total_amount,
    AVG(retry_count) AS avg_retries
FROM settlement_transactions
WHERE status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
GROUP BY status
ORDER BY remaining_count DESC;

SELECT
    t.id,
    t.payment_id,
    t.status,
    t.error_message,
    t.retry_count,
    t.amount,
    t.currency,
    t.created_at
FROM settlement_transactions t
WHERE t.error_message IS NOT NULL
  AND t.created_at >= NOW() - INTERVAL '24 hours'
ORDER BY t.created_at DESC
LIMIT 200;

SELECT
    'GL Posting Status' AS report_type,
    COUNT(*) FILTER (WHERE gl_posted = true) AS gl_posted_count,
    COUNT(*) FILTER (WHERE gl_posted = false) AS gl_not_posted_count,
    COUNT(*) AS total_transactions
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days';

SELECT
    vault_id,
    COUNT(*) AS total_txns,
    COUNT(*) FILTER (WHERE status IN ('posted', 'completed', 'settled')) AS successful,
    COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS pending_or_failed,
    ROUND(COUNT(*) FILTER (WHERE status IN ('posted', 'completed', 'settled')) * 100.0 / COUNT(*), 2) AS success_rate_pct,
    SUM(amount) AS total_amount,
    currency
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days'
GROUP BY vault_id, currency
HAVING COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) > 0
ORDER BY pending_or_failed DESC
LIMIT 20;


WITH before_snapshot AS (
    SELECT
        COUNT(*) AS before_pending
    FROM settlement_transactions
    WHERE status NOT IN ('posted', 'completed', 'settled')
      AND created_at >= NOW() - INTERVAL '180 days'
      AND created_at < NOW() - INTERVAL '1 hour'
),
after_snapshot AS (
    SELECT
        COUNT(*) AS after_pending
    FROM settlement_transactions
    WHERE status NOT IN ('posted', 'completed', 'settled')
      AND created_at >= NOW() - INTERVAL '180 days'
)
SELECT
    b.before_pending,
    a.after_pending,
    b.before_pending - a.after_pending AS resolved_count,
    CASE
        WHEN b.before_pending > 0 THEN
            ROUND((b.before_pending - a.after_pending) * 100.0 / b.before_pending, 2)
        ELSE 0
    END AS resolution_rate_pct
FROM before_snapshot b, after_snapshot a;

SELECT
    id,
    payment_id,
    status,
    amount,
    currency,
    vault_id,
    settled_at,
    posted_at
FROM settlement_transactions
WHERE status IN ('posted', 'completed', 'settled')
  AND (settled_at >= NOW() - INTERVAL '60 minutes' OR posted_at >= NOW() - INTERVAL '60 minutes')
ORDER BY COALESCE(settled_at, posted_at) DESC
LIMIT 50;

SELECT
    'VALIDATION SUMMARY' AS report_section,
    (SELECT COUNT(*) FROM settlement_transactions WHERE status IN ('posted', 'completed', 'settled') AND created_at >= NOW() - INTERVAL '180 days') AS total_successful,
    (SELECT COUNT(*) FROM settlement_transactions WHERE status NOT IN ('posted', 'completed', 'settled') AND created_at >= NOW() - INTERVAL '180 days') AS total_pending,
    (SELECT COUNT(*) FROM settlement_transactions WHERE error_message IS NOT NULL AND created_at >= NOW() - INTERVAL '24 hours') AS errors_last_24h,
    (SELECT COUNT(*) FROM settlement_transactions WHERE gl_posted = false AND created_at >= NOW() - INTERVAL '180 days') AS not_gl_posted,
    NOW() AS validation_timestamp;
=======

SELECT
    'Recently Processed' AS report_type,
    COUNT(*) AS processed_count,
    SUM(amount) AS total_amount,
    STRING_AGG(DISTINCT currency, ', ') AS currencies
FROM settlement_transactions
WHERE status IN ('posted', 'completed', 'settled')
  AND (posted_at >= NOW() - INTERVAL '60 minutes' OR settled_at >= NOW() - INTERVAL '60 minutes')
  AND created_at >= NOW() - INTERVAL '180 days';

SELECT
    id,
    payment_id AS external_id,
    status,
    gl_posted,
    error_message,
    retry_count,
    amount,
    currency,
    created_at
FROM settlement_transactions
WHERE status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
ORDER BY created_at DESC
LIMIT 200;

SELECT
    status,
    COUNT(*) AS remaining_count,
    SUM(amount) AS total_amount,
    AVG(retry_count) AS avg_retries
FROM settlement_transactions
WHERE status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
GROUP BY status
ORDER BY remaining_count DESC;

SELECT
    t.id,
    t.payment_id,
    t.status,
    t.error_message,
    t.retry_count,
    t.amount,
    t.currency,
    t.created_at
FROM settlement_transactions t
WHERE t.error_message IS NOT NULL
  AND t.created_at >= NOW() - INTERVAL '24 hours'
ORDER BY t.created_at DESC
LIMIT 200;

SELECT
    'GL Posting Status' AS report_type,
    COUNT(*) FILTER (WHERE gl_posted = true) AS gl_posted_count,
    COUNT(*) FILTER (WHERE gl_posted = false) AS gl_not_posted_count,
    COUNT(*) AS total_transactions
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days';

SELECT
    vault_id,
    COUNT(*) AS total_txns,
    COUNT(*) FILTER (WHERE status IN ('posted', 'completed', 'settled')) AS successful,
    COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS pending_or_failed,
    ROUND(COUNT(*) FILTER (WHERE status IN ('posted', 'completed', 'settled')) * 100.0 / COUNT(*), 2) AS success_rate_pct,
    SUM(amount) AS total_amount,
    currency
FROM settlement_transactions
WHERE created_at >= NOW() - INTERVAL '180 days'
GROUP BY vault_id, currency
HAVING COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) > 0
ORDER BY pending_or_failed DESC
LIMIT 20;


WITH before_snapshot AS (
    SELECT
        COUNT(*) AS before_pending
    FROM settlement_transactions
    WHERE status NOT IN ('posted', 'completed', 'settled')
      AND created_at >= NOW() - INTERVAL '180 days'
      AND created_at < NOW() - INTERVAL '1 hour'
),
after_snapshot AS (
    SELECT
        COUNT(*) AS after_pending
    FROM settlement_transactions
    WHERE status NOT IN ('posted', 'completed', 'settled')
      AND created_at >= NOW() - INTERVAL '180 days'
)
SELECT
    b.before_pending,
    a.after_pending,
    b.before_pending - a.after_pending AS resolved_count,
    CASE
        WHEN b.before_pending > 0 THEN
            ROUND((b.before_pending - a.after_pending) * 100.0 / b.before_pending, 2)
        ELSE 0
    END AS resolution_rate_pct
FROM before_snapshot b, after_snapshot a;

SELECT
    id,
    payment_id,
    status,
    amount,
    currency,
    vault_id,
    settled_at,
    posted_at
FROM settlement_transactions
WHERE status IN ('posted', 'completed', 'settled')
  AND (settled_at >= NOW() - INTERVAL '60 minutes' OR posted_at >= NOW() - INTERVAL '60 minutes')
ORDER BY COALESCE(settled_at, posted_at) DESC
LIMIT 50;

SELECT
    'VALIDATION SUMMARY' AS report_section,
    (SELECT COUNT(*) FROM settlement_transactions WHERE status IN ('posted', 'completed', 'settled') AND created_at >= NOW() - INTERVAL '180 days') AS total_successful,
    (SELECT COUNT(*) FROM settlement_transactions WHERE status NOT IN ('posted', 'completed', 'settled') AND created_at >= NOW() - INTERVAL '180 days') AS total_pending,
    (SELECT COUNT(*) FROM settlement_transactions WHERE error_message IS NOT NULL AND created_at >= NOW() - INTERVAL '24 hours') AS errors_last_24h,
    (SELECT COUNT(*) FROM settlement_transactions WHERE gl_posted = false AND created_at >= NOW() - INTERVAL '180 days') AS not_gl_posted,
    NOW() AS validation_timestamp;
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
