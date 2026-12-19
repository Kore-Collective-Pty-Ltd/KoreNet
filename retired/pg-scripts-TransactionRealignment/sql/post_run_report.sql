<<<<<<< origin/main

SELECT
    'EXECUTIVE SUMMARY' AS section,
    NOW() AS report_timestamp,
    '{{TS}}' AS backup_timestamp;

WITH backup_stats AS (
    SELECT
        COUNT(*) AS backup_total,
        COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS backup_pending,
        COUNT(*) FILTER (WHERE error_message IS NOT NULL) AS backup_errors,
        SUM(amount) AS backup_amount
    FROM settlement_transactions_backup_{{TS}}
),
current_stats AS (
    SELECT
        COUNT(*) AS current_total,
        COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS current_pending,
        COUNT(*) FILTER (WHERE error_message IS NOT NULL) AS current_errors,
        SUM(amount) AS current_amount
    FROM settlement_transactions
    WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
)
SELECT
    'Before/After Comparison' AS metric_group,
    b.backup_total AS before_total,
    c.current_total AS after_total,
    b.backup_pending AS before_pending,
    c.current_pending AS after_pending,
    b.backup_pending - c.current_pending AS resolved_count,
    CASE
        WHEN b.backup_pending > 0 THEN
            ROUND((b.backup_pending - c.current_pending) * 100.0 / b.backup_pending, 2)
        ELSE 0
    END AS resolution_rate_pct,
    b.backup_errors AS before_errors,
    c.current_errors AS after_errors,
    b.backup_amount AS before_amount,
    c.current_amount AS after_amount
FROM backup_stats b, current_stats c;

SELECT
    'Status Distribution' AS metric_group,
    COALESCE(b.status, c.status) AS status,
    COALESCE(b.before_count, 0) AS before_count,
    COALESCE(c.after_count, 0) AS after_count,
    COALESCE(c.after_count, 0) - COALESCE(b.before_count, 0) AS change
FROM (
    SELECT status, COUNT(*) AS before_count
    FROM settlement_transactions_backup_{{TS}}
    GROUP BY status
) b
FULL OUTER JOIN (
    SELECT status, COUNT(*) AS after_count
    FROM settlement_transactions
    WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
    GROUP BY status
) c ON b.status = c.status
ORDER BY COALESCE(c.after_count, 0) DESC;

WITH backup_gl AS (
    SELECT
        COUNT(*) FILTER (WHERE gl_posted = true) AS before_posted,
        COUNT(*) FILTER (WHERE gl_posted = false) AS before_not_posted
    FROM settlement_transactions_backup_{{TS}}
),
current_gl AS (
    SELECT
        COUNT(*) FILTER (WHERE gl_posted = true) AS after_posted,
        COUNT(*) FILTER (WHERE gl_posted = false) AS after_not_posted
    FROM settlement_transactions
    WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
)
SELECT
    'GL Posting Improvements' AS metric_group,
    b.before_posted,
    c.after_posted,
    c.after_posted - b.before_posted AS posted_improvement,
    b.before_not_posted,
    c.after_not_posted,
    b.before_not_posted - c.after_not_posted AS not_posted_reduction
FROM backup_gl b, current_gl c;

SELECT
    'Error Resolution' AS metric_group,
    (SELECT COUNT(*) FROM settlement_transactions_backup_{{TS}} WHERE error_message IS NOT NULL) AS errors_before,
    (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}}) AND error_message IS NOT NULL) AS errors_after,
    (SELECT COUNT(*) FROM settlement_transactions_backup_{{TS}} WHERE error_message IS NOT NULL) -
    (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}}) AND error_message IS NOT NULL) AS errors_resolved;

SELECT
    'Top Resolved Transactions' AS section,
    t.id,
    t.payment_id,
    b.status AS before_status,
    t.status AS after_status,
    t.amount,
    t.currency,
    t.vault_id,
    b.error_message AS before_error,
    t.error_message AS after_error,
    t.settled_at,
    t.posted_at
FROM settlement_transactions t
INNER JOIN settlement_transactions_backup_{{TS}} b ON t.id = b.id
WHERE b.status NOT IN ('posted', 'completed', 'settled')
  AND t.status IN ('posted', 'completed', 'settled')
ORDER BY t.amount DESC
LIMIT 20;

SELECT
    'Remaining Issues' AS section,
    t.id,
    t.payment_id,
    t.status,
    t.error_message,
    t.retry_count,
    t.gl_posted,
    t.amount,
    t.currency,
    t.vault_id,
    t.created_at
FROM settlement_transactions t
WHERE t.id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
  AND t.status NOT IN ('posted', 'completed', 'settled')
ORDER BY t.amount DESC
LIMIT 50;

SELECT
    'Processing Time Analysis' AS metric_group,
    COUNT(*) AS processed_count,
    AVG(EXTRACT(EPOCH FROM (COALESCE(settled_at, posted_at) - created_at))) AS avg_processing_seconds,
    MIN(EXTRACT(EPOCH FROM (COALESCE(settled_at, posted_at) - created_at))) AS min_processing_seconds,
    MAX(EXTRACT(EPOCH FROM (COALESCE(settled_at, posted_at) - created_at))) AS max_processing_seconds
FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
  AND status IN ('posted', 'completed', 'settled')
  AND (settled_at IS NOT NULL OR posted_at IS NOT NULL);

SELECT
    'Currency Breakdown' AS section,
    t.currency,
    COUNT(*) AS total_txns,
    COUNT(*) FILTER (WHERE t.status IN ('posted', 'completed', 'settled')) AS successful,
    COUNT(*) FILTER (WHERE t.status NOT IN ('posted', 'completed', 'settled')) AS pending,
    SUM(t.amount) AS total_amount,
    SUM(t.amount) FILTER (WHERE t.status IN ('posted', 'completed', 'settled')) AS successful_amount
FROM settlement_transactions t
WHERE t.id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
GROUP BY t.currency
ORDER BY total_amount DESC;

SELECT
    'Vault Performance' AS section,
    t.vault_id,
    COUNT(*) AS total_txns,
    COUNT(*) FILTER (WHERE t.status IN ('posted', 'completed', 'settled')) AS successful,
    COUNT(*) FILTER (WHERE t.status NOT IN ('posted', 'completed', 'settled')) AS pending,
    ROUND(COUNT(*) FILTER (WHERE t.status IN ('posted', 'completed', 'settled')) * 100.0 / COUNT(*), 2) AS success_rate_pct,
    SUM(t.amount) AS total_amount
FROM settlement_transactions t
WHERE t.id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
GROUP BY t.vault_id
ORDER BY total_txns DESC
LIMIT 20;

SELECT
    'REPORT COMPLETE' AS status,
    NOW() AS generated_at,
    '{{TS}}' AS backup_reference;
=======

SELECT
    'EXECUTIVE SUMMARY' AS section,
    NOW() AS report_timestamp,
    '{{TS}}' AS backup_timestamp;

WITH backup_stats AS (
    SELECT
        COUNT(*) AS backup_total,
        COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS backup_pending,
        COUNT(*) FILTER (WHERE error_message IS NOT NULL) AS backup_errors,
        SUM(amount) AS backup_amount
    FROM settlement_transactions_backup_{{TS}}
),
current_stats AS (
    SELECT
        COUNT(*) AS current_total,
        COUNT(*) FILTER (WHERE status NOT IN ('posted', 'completed', 'settled')) AS current_pending,
        COUNT(*) FILTER (WHERE error_message IS NOT NULL) AS current_errors,
        SUM(amount) AS current_amount
    FROM settlement_transactions
    WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
)
SELECT
    'Before/After Comparison' AS metric_group,
    b.backup_total AS before_total,
    c.current_total AS after_total,
    b.backup_pending AS before_pending,
    c.current_pending AS after_pending,
    b.backup_pending - c.current_pending AS resolved_count,
    CASE
        WHEN b.backup_pending > 0 THEN
            ROUND((b.backup_pending - c.current_pending) * 100.0 / b.backup_pending, 2)
        ELSE 0
    END AS resolution_rate_pct,
    b.backup_errors AS before_errors,
    c.current_errors AS after_errors,
    b.backup_amount AS before_amount,
    c.current_amount AS after_amount
FROM backup_stats b, current_stats c;

SELECT
    'Status Distribution' AS metric_group,
    COALESCE(b.status, c.status) AS status,
    COALESCE(b.before_count, 0) AS before_count,
    COALESCE(c.after_count, 0) AS after_count,
    COALESCE(c.after_count, 0) - COALESCE(b.before_count, 0) AS change
FROM (
    SELECT status, COUNT(*) AS before_count
    FROM settlement_transactions_backup_{{TS}}
    GROUP BY status
) b
FULL OUTER JOIN (
    SELECT status, COUNT(*) AS after_count
    FROM settlement_transactions
    WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
    GROUP BY status
) c ON b.status = c.status
ORDER BY COALESCE(c.after_count, 0) DESC;

WITH backup_gl AS (
    SELECT
        COUNT(*) FILTER (WHERE gl_posted = true) AS before_posted,
        COUNT(*) FILTER (WHERE gl_posted = false) AS before_not_posted
    FROM settlement_transactions_backup_{{TS}}
),
current_gl AS (
    SELECT
        COUNT(*) FILTER (WHERE gl_posted = true) AS after_posted,
        COUNT(*) FILTER (WHERE gl_posted = false) AS after_not_posted
    FROM settlement_transactions
    WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
)
SELECT
    'GL Posting Improvements' AS metric_group,
    b.before_posted,
    c.after_posted,
    c.after_posted - b.before_posted AS posted_improvement,
    b.before_not_posted,
    c.after_not_posted,
    b.before_not_posted - c.after_not_posted AS not_posted_reduction
FROM backup_gl b, current_gl c;

SELECT
    'Error Resolution' AS metric_group,
    (SELECT COUNT(*) FROM settlement_transactions_backup_{{TS}} WHERE error_message IS NOT NULL) AS errors_before,
    (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}}) AND error_message IS NOT NULL) AS errors_after,
    (SELECT COUNT(*) FROM settlement_transactions_backup_{{TS}} WHERE error_message IS NOT NULL) -
    (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}}) AND error_message IS NOT NULL) AS errors_resolved;

SELECT
    'Top Resolved Transactions' AS section,
    t.id,
    t.payment_id,
    b.status AS before_status,
    t.status AS after_status,
    t.amount,
    t.currency,
    t.vault_id,
    b.error_message AS before_error,
    t.error_message AS after_error,
    t.settled_at,
    t.posted_at
FROM settlement_transactions t
INNER JOIN settlement_transactions_backup_{{TS}} b ON t.id = b.id
WHERE b.status NOT IN ('posted', 'completed', 'settled')
  AND t.status IN ('posted', 'completed', 'settled')
ORDER BY t.amount DESC
LIMIT 20;

SELECT
    'Remaining Issues' AS section,
    t.id,
    t.payment_id,
    t.status,
    t.error_message,
    t.retry_count,
    t.gl_posted,
    t.amount,
    t.currency,
    t.vault_id,
    t.created_at
FROM settlement_transactions t
WHERE t.id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
  AND t.status NOT IN ('posted', 'completed', 'settled')
ORDER BY t.amount DESC
LIMIT 50;

SELECT
    'Processing Time Analysis' AS metric_group,
    COUNT(*) AS processed_count,
    AVG(EXTRACT(EPOCH FROM (COALESCE(settled_at, posted_at) - created_at))) AS avg_processing_seconds,
    MIN(EXTRACT(EPOCH FROM (COALESCE(settled_at, posted_at) - created_at))) AS min_processing_seconds,
    MAX(EXTRACT(EPOCH FROM (COALESCE(settled_at, posted_at) - created_at))) AS max_processing_seconds
FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
  AND status IN ('posted', 'completed', 'settled')
  AND (settled_at IS NOT NULL OR posted_at IS NOT NULL);

SELECT
    'Currency Breakdown' AS section,
    t.currency,
    COUNT(*) AS total_txns,
    COUNT(*) FILTER (WHERE t.status IN ('posted', 'completed', 'settled')) AS successful,
    COUNT(*) FILTER (WHERE t.status NOT IN ('posted', 'completed', 'settled')) AS pending,
    SUM(t.amount) AS total_amount,
    SUM(t.amount) FILTER (WHERE t.status IN ('posted', 'completed', 'settled')) AS successful_amount
FROM settlement_transactions t
WHERE t.id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
GROUP BY t.currency
ORDER BY total_amount DESC;

SELECT
    'Vault Performance' AS section,
    t.vault_id,
    COUNT(*) AS total_txns,
    COUNT(*) FILTER (WHERE t.status IN ('posted', 'completed', 'settled')) AS successful,
    COUNT(*) FILTER (WHERE t.status NOT IN ('posted', 'completed', 'settled')) AS pending,
    ROUND(COUNT(*) FILTER (WHERE t.status IN ('posted', 'completed', 'settled')) * 100.0 / COUNT(*), 2) AS success_rate_pct,
    SUM(t.amount) AS total_amount
FROM settlement_transactions t
WHERE t.id IN (SELECT id FROM settlement_transactions_backup_{{TS}})
GROUP BY t.vault_id
ORDER BY total_txns DESC
LIMIT 20;

SELECT
    'REPORT COMPLETE' AS status,
    NOW() AS generated_at,
    '{{TS}}' AS backup_reference;
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
