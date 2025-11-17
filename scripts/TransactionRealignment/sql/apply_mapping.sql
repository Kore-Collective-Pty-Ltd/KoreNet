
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
    v."VaultType",
    t.currency,
    v."Jurisdiction",
    t.gl_account AS current_gl_account,
    m.gl_account AS proposed_gl_account,
    m.priority AS mapping_priority
FROM settlement_transactions t
LEFT JOIN "Vaults" v ON v."Id" = t.vault_id
LEFT JOIN LATERAL (
    SELECT gl_account, priority
    FROM default_gl_map
    WHERE (vault_type = v."VaultType" OR vault_type IS NULL)
      AND (currency = t.currency OR currency IS NULL)
      AND (jurisdiction = v."Jurisdiction"::TEXT OR jurisdiction IS NULL)
    ORDER BY priority ASC
    LIMIT 1
) m ON true
WHERE (t.gl_account IS NULL OR t.gl_account = '')
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days'
  AND m.gl_account IS NOT NULL
ORDER BY t.created_at DESC
LIMIT 100;

BEGIN;

WITH mapping_cte AS (
    SELECT DISTINCT ON (t.id)
        t.id,
        m.gl_account,
        m.priority
    FROM settlement_transactions t
    LEFT JOIN "Vaults" v ON v."Id" = t.vault_id
    LEFT JOIN default_gl_map m ON (
        (m.vault_type = v."VaultType" OR m.vault_type IS NULL)
        AND (m.currency = t.currency OR m.currency IS NULL)
        AND (m.jurisdiction = v."Jurisdiction"::TEXT OR m.jurisdiction IS NULL)
    )
    WHERE (t.gl_account IS NULL OR t.gl_account = '')
      AND t.status NOT IN ('posted', 'completed', 'settled')
      AND t.created_at >= NOW() - INTERVAL '180 days'
      AND m.gl_account IS NOT NULL
    ORDER BY t.id, m.priority ASC
)
UPDATE settlement_transactions t
SET 
    gl_account = m.gl_account,
    last_error = NULL,
    retry_count = CASE WHEN last_error IS NOT NULL THEN retry_count + 1 ELSE retry_count END
FROM mapping_cte m
WHERE t.id = m.id;

SELECT 
    'Mappings Applied' AS operation,
    COUNT(*) AS records_updated
FROM settlement_transactions
WHERE gl_account IS NOT NULL 
  AND gl_account != ''
  AND status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days';

COMMIT;

SELECT 
    gl_account,
    COUNT(*) AS txn_count,
    SUM(amount) AS total_amount,
    currency
FROM settlement_transactions
WHERE status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
  AND gl_account IS NOT NULL
GROUP BY gl_account, currency
ORDER BY txn_count DESC;
