<<<<<<< origin/main

BEGIN;

UPDATE settlement_transactions
SET
    status = CASE
        WHEN status IN ('failed', 'error', 'pending') THEN 'pending'
        ELSE status
    END,
    error_message = NULL,
    retry_count = retry_count + 1
WHERE (
    status NOT IN ('posted', 'completed', 'settled')
    OR gl_posted = false
)
  AND created_at >= NOW() - INTERVAL '180 days';

SELECT
    'Settlement Transactions Marked' AS operation,
    COUNT(*) AS records_marked,
    SUM(amount) AS total_amount,
    STRING_AGG(DISTINCT currency, ', ') AS currencies
FROM settlement_transactions
WHERE status = 'pending'
  AND created_at >= NOW() - INTERVAL '180 days';

SELECT
    'Summary' AS report_type,
    (SELECT COUNT(*) FROM settlement_transactions WHERE status = 'pending' AND created_at >= NOW() - INTERVAL '180 days') AS pending_settlements,
    (SELECT SUM(amount) FROM settlement_transactions WHERE status = 'pending' AND created_at >= NOW() - INTERVAL '180 days') AS total_settlement_amount;

COMMIT;

DO $$
BEGIN
    RAISE NOTICE 'Transactions marked for realignment at: %', NOW();
    RAISE NOTICE 'Ready for realignment job execution';
END $$;
=======

BEGIN;

UPDATE settlement_transactions
SET
    status = CASE
        WHEN status IN ('failed', 'error', 'pending') THEN 'pending'
        ELSE status
    END,
    error_message = NULL,
    retry_count = retry_count + 1
WHERE (
    status NOT IN ('posted', 'completed', 'settled')
    OR gl_posted = false
)
  AND created_at >= NOW() - INTERVAL '180 days';

SELECT
    'Settlement Transactions Marked' AS operation,
    COUNT(*) AS records_marked,
    SUM(amount) AS total_amount,
    STRING_AGG(DISTINCT currency, ', ') AS currencies
FROM settlement_transactions
WHERE status = 'pending'
  AND created_at >= NOW() - INTERVAL '180 days';

SELECT
    'Summary' AS report_type,
    (SELECT COUNT(*) FROM settlement_transactions WHERE status = 'pending' AND created_at >= NOW() - INTERVAL '180 days') AS pending_settlements,
    (SELECT SUM(amount) FROM settlement_transactions WHERE status = 'pending' AND created_at >= NOW() - INTERVAL '180 days') AS total_settlement_amount;

COMMIT;

DO $$
BEGIN
    RAISE NOTICE 'Transactions marked for realignment at: %', NOW();
    RAISE NOTICE 'Ready for realignment job execution';
END $$;
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
