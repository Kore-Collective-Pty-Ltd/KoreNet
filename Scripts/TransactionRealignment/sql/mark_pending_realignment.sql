
BEGIN;

UPDATE settlement_transactions
SET 
    status = CASE 
        WHEN status IN ('failed', 'error', 'pending') THEN 'pending'
        ELSE status
    END,
    last_error = NULL,
    retry_count = retry_count + 1
WHERE (
    status NOT IN ('posted', 'completed', 'settled')
    OR gl_posted = false
    OR (gl_account IS NOT NULL AND gl_account != '' AND gl_posted = false)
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

UPDATE "StagedTransactions"
SET 
    state = 0,  -- Prepared state
    expires_at = NOW() + INTERVAL '24 hours'
WHERE state = 2  -- Aborted state
  AND prepared_at >= NOW() - INTERVAL '180 days';

SELECT 
    'Staged Transactions Marked' AS operation,
    COUNT(*) AS records_marked,
    SUM(amount) AS total_amount,
    STRING_AGG(DISTINCT currency, ', ') AS currencies
FROM "StagedTransactions"
WHERE state = 0
  AND prepared_at >= NOW() - INTERVAL '180 days';

SELECT 
    'Summary' AS report_type,
    (SELECT COUNT(*) FROM settlement_transactions WHERE status = 'pending' AND created_at >= NOW() - INTERVAL '180 days') AS pending_settlements,
    (SELECT COUNT(*) FROM "StagedTransactions" WHERE state = 0 AND prepared_at >= NOW() - INTERVAL '180 days') AS prepared_staged,
    (SELECT SUM(amount) FROM settlement_transactions WHERE status = 'pending' AND created_at >= NOW() - INTERVAL '180 days') AS total_settlement_amount,
    (SELECT SUM(amount) FROM "StagedTransactions" WHERE state = 0 AND prepared_at >= NOW() - INTERVAL '180 days') AS total_staged_amount;

COMMIT;

DO $$
BEGIN
    RAISE NOTICE 'Transactions marked for realignment at: %', NOW();
    RAISE NOTICE 'Ready for realignment job execution';
END $$;
