<<<<<<< origin/main
-- RETIRED (fail-closed): ungated GL-posting migration; intentionally non-executable.
-- Historical source is preserved in Git at commit 7271e6018d1d8eb81737fc523c1ba059c93bfa0b.
-- Do not apply the historical PostgreSQL mapping or infer posting from internal records.
-- Any replacement must use the authorized Azure SQL runbook and independently sourced
-- bank confirmation, with approval, reconciliation and idempotency controls.
=======

CREATE TEMP TABLE IF NOT EXISTS default_gl_map (
    vault_type TEXT,
    currency TEXT,
    jurisdiction TEXT,
    gl_account TEXT,
    priority INT DEFAULT 100
);

INSERT INTO default_gl_map (vault_type, currency, jurisdiction, gl_account, priority) VALUES
('INSTITUTIONAL', 'USD', 'SARB', 'GL-1000-USD-SARB', 10),
('INSTITUTIONAL', 'EUR', 'SARB', 'GL-1100-EUR-SARB', 10),
('INSTITUTIONAL', 'ZAR', 'SARB', 'GL-1200-ZAR-SARB', 10),
('SOVEREIGN', 'USD', 'SARB', 'GL-2000-USD-SARB', 10),
('SOVEREIGN', 'EUR', 'SARB', 'GL-2100-EUR-SARB', 10),

('INSTITUTIONAL', 'USD', NULL, 'GL-1000-USD', 50),
('INSTITUTIONAL', 'EUR', NULL, 'GL-1100-EUR', 50),
('INSTITUTIONAL', 'ZAR', NULL, 'GL-1200-ZAR', 50),
('INSTITUTIONAL', 'GBP', NULL, 'GL-1300-GBP', 50),
('INSTITUTIONAL', 'USDT', NULL, 'GL-1400-USDT', 50),
('INSTITUTIONAL', 'BTC', NULL, 'GL-1500-BTC', 50),

('INSTITUTIONAL', NULL, NULL, 'GL-1000-DEFAULT', 90),
('SOVEREIGN', NULL, NULL, 'GL-2000-DEFAULT', 90),
('EXCHANGE', NULL, NULL, 'GL-3000-DEFAULT', 90),
('CUSTODIAL', NULL, NULL, 'GL-4000-DEFAULT', 90)
ON CONFLICT DO NOTHING;

SELECT
    t.id,
    t.payment_id,
    t.vault_id,
    t.currency,
    t.gl_posted AS current_gl_posted,
    t.amount,
    t.status
FROM settlement_transactions t
WHERE t.gl_posted = false
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days'
ORDER BY t.created_at DESC
LIMIT 100;

BEGIN;

UPDATE settlement_transactions t
SET
    gl_posted = true,
    error_message = NULL,
    retry_count = CASE WHEN error_message IS NOT NULL THEN retry_count + 1 ELSE retry_count END,
    posted_at = NOW()
WHERE t.gl_posted = false
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days';

SELECT
    'GL Posting Applied' AS operation,
    COUNT(*) AS records_updated
FROM settlement_transactions
WHERE gl_posted = true
  AND posted_at >= NOW() - INTERVAL '1 hour'
  AND created_at >= NOW() - INTERVAL '180 days';

COMMIT;

SELECT
    gl_posted,
    COUNT(*) AS txn_count,
    SUM(amount) AS total_amount,
    currency
FROM settlement_transactions
WHERE status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
GROUP BY gl_posted, currency
ORDER BY txn_count DESC;
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
