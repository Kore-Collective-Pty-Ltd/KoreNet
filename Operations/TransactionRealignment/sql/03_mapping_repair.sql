
\echo '========================================='
\echo 'KoreNet GL Account Mapping Repair'
\echo '========================================='
\echo ''

\echo '1. Creating default GL mapping table...'

CREATE TABLE IF NOT EXISTS default_gl_mapping (
    id SERIAL PRIMARY KEY,
    vault_type TEXT,
    jurisdiction TEXT,
    currency TEXT,
    gl_account TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(vault_type, jurisdiction, currency)
);

INSERT INTO default_gl_mapping (vault_type, jurisdiction, currency, gl_account, description)
VALUES
    ('Standard', 'SARB', 'ZAR', 'GL-1000-ZAR-STD', 'Standard Vault - South Africa - ZAR'),
    ('Standard', 'SARB', 'USD', 'GL-1001-USD-STD', 'Standard Vault - South Africa - USD'),
    ('Standard', 'SARB', 'EUR', 'GL-1002-EUR-STD', 'Standard Vault - South Africa - EUR'),
    ('Institutional', 'SARB', 'ZAR', 'GL-2000-ZAR-INST', 'Institutional Vault - South Africa - ZAR'),
    ('Institutional', 'SARB', 'USD', 'GL-2001-USD-INST', 'Institutional Vault - South Africa - USD'),
    ('Institutional', 'SARB', 'EUR', 'GL-2002-EUR-INST', 'Institutional Vault - South Africa - EUR'),
    ('Sovereign', 'SARB', 'ZAR', 'GL-3000-ZAR-SOV', 'Sovereign Vault - South Africa - ZAR'),
    ('Sovereign', 'SARB', 'USD', 'GL-3001-USD-SOV', 'Sovereign Vault - South Africa - USD'),
    ('Infinity', NULL, 'USD', 'GL-4000-USD-INF', 'Infinity Vault - USD'),
    ('Infinity', NULL, 'EUR', 'GL-4001-EUR-INF', 'Infinity Vault - EUR'),
    ('Infinity', NULL, 'BTC', 'GL-4010-BTC-INF', 'Infinity Vault - BTC'),
    ('Infinity', NULL, 'ETH', 'GL-4011-ETH-INF', 'Infinity Vault - ETH'),
    ('Infinity', NULL, 'USDT', 'GL-4012-USDT-INF', 'Infinity Vault - USDT'),
    ('Exchange', NULL, 'USD', 'GL-5000-USD-EXC', 'Exchange Vault - USD'),
    ('Exchange', NULL, 'BTC', 'GL-5010-BTC-EXC', 'Exchange Vault - BTC'),
    ('Mirror', NULL, 'USD', 'GL-6000-USD-MIR', 'Mirror Vault - USD'),
    ('Standard', 'Barclays', 'GBP', 'GL-1100-GBP-BAR', 'Standard Vault - Barclays - GBP'),
    ('Standard', 'Barclays', 'USD', 'GL-1101-USD-BAR', 'Standard Vault - Barclays - USD'),
    ('Standard', 'Oman', 'OMR', 'GL-1200-OMR-OMN', 'Standard Vault - Oman - OMR'),
    ('Standard', 'Oman', 'USD', 'GL-1201-USD-OMN', 'Standard Vault - Oman - USD'),
    ('Standard', 'Philippines', 'PHP', 'GL-1300-PHP-PHL', 'Standard Vault - Philippines - PHP'),
    ('Standard', 'Philippines', 'USD', 'GL-1301-USD-PHL', 'Standard Vault - Philippines - USD'),
    ('Standard', 'HongKong', 'HKD', 'GL-1400-HKD-HKG', 'Standard Vault - Hong Kong - HKD'),
    ('Standard', 'HongKong', 'USD', 'GL-1401-USD-HKG', 'Standard Vault - Hong Kong - USD')
ON CONFLICT (vault_type, jurisdiction, currency) DO NOTHING;

\echo 'Default GL mapping table created and populated'
\echo ''

\echo '2. Dry Run - Showing unmapped transactions...'
\echo ''

SELECT 
    st.id,
    st.payment_id,
    st.vault_id,
    st.gl_account AS current_gl_account,
    st.currency,
    st.amount,
    v."VaultType" AS vault_type,
    v."Jurisdiction" AS jurisdiction,
    glm.gl_account AS proposed_gl_account,
    glm.description AS mapping_description
FROM settlement_transactions st
LEFT JOIN "Vaults" v ON v."Id" = st.vault_id
LEFT JOIN default_gl_mapping glm ON (
    glm.vault_type = v."VaultType"::TEXT
    AND (glm.jurisdiction = v."Jurisdiction"::TEXT OR glm.jurisdiction IS NULL)
    AND glm.currency = st.currency
)
WHERE (st.gl_account IS NULL OR st.gl_account = '')
AND st.status NOT IN ('SETTLED', 'COMPLETED', 'POSTED', 'RECONCILED')
AND st.created_at >= NOW() - INTERVAL '180 days'
ORDER BY st.created_at DESC
LIMIT 50;

\echo ''
\echo 'Review the proposed mappings above before proceeding'
\echo ''

\echo '3. Applying GL account mappings...'
\echo 'This operation is wrapped in a transaction for safety'
\echo ''

BEGIN;

WITH mapping_updates AS (
    SELECT 
        st.id,
        COALESCE(
            (SELECT gl_account FROM default_gl_mapping 
             WHERE vault_type = v."VaultType"::TEXT 
             AND jurisdiction = v."Jurisdiction"::TEXT 
             AND currency = st.currency 
             LIMIT 1),
            (SELECT gl_account FROM default_gl_mapping 
             WHERE vault_type = v."VaultType"::TEXT 
             AND jurisdiction IS NULL 
             AND currency = st.currency 
             LIMIT 1),
            'GL-9999-' || st.currency || '-UNMAPPED'
        ) AS new_gl_account
    FROM settlement_transactions st
    LEFT JOIN "Vaults" v ON v."Id" = st.vault_id
    WHERE (st.gl_account IS NULL OR st.gl_account = '')
    AND st.status NOT IN ('SETTLED', 'COMPLETED', 'POSTED', 'RECONCILED')
    AND st.created_at >= NOW() - INTERVAL '180 days'
)
UPDATE settlement_transactions st
SET 
    gl_account = mu.new_gl_account,
    last_error = CASE 
        WHEN mu.new_gl_account LIKE '%UNMAPPED%' 
        THEN 'GL account auto-mapped to unmapped account - requires manual review'
        ELSE NULL
    END
FROM mapping_updates mu
WHERE st.id = mu.id;

DO $$
DECLARE
    updated_count INTEGER;
BEGIN
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % settlement transactions with GL account mappings', updated_count;
END $$;

COMMIT;

\echo ''
\echo 'GL account mapping completed'
\echo ''

\echo '4. Verification - Showing updated mappings...'
\echo ''

SELECT 
    st.id,
    st.payment_id,
    st.vault_id,
    st.gl_account,
    st.currency,
    st.amount,
    st.status,
    v."VaultType" AS vault_type,
    v."Jurisdiction" AS jurisdiction
FROM settlement_transactions st
LEFT JOIN "Vaults" v ON v."Id" = st.vault_id
WHERE st.gl_account IS NOT NULL
AND st.status NOT IN ('SETTLED', 'COMPLETED', 'POSTED', 'RECONCILED')
AND st.created_at >= NOW() - INTERVAL '180 days'
ORDER BY st.created_at DESC
LIMIT 50;

\echo ''
\echo '========================================='
\echo 'GL Account Mapping Repair Completed'
\echo '========================================='
