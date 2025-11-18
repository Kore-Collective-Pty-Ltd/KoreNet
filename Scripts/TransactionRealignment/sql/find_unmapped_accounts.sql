
SELECT 
    t.id,
    t.payment_id AS external_id,
    t.vault_id AS account_id,
    t.gl_account,
    t.currency,
    t.amount,
    t.status,
    t.bank_name,
    t.bank_swift,
    t.created_at
FROM settlement_transactions t
WHERE (t.gl_account IS NULL OR t.gl_account = '')
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days'
ORDER BY t.created_at DESC;

SELECT 
    vault_id,
    currency,
    COUNT(*) AS unmapped_count,
    SUM(amount) AS total_amount,
    bank_name,
    bank_swift
FROM settlement_transactions
WHERE (gl_account IS NULL OR gl_account = '')
  AND status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
GROUP BY vault_id, currency, bank_name, bank_swift
ORDER BY unmapped_count DESC;

SELECT 
    v."Id" AS vault_id,
    v."VaultName",
    v."Currency",
    v."VaultType",
    v."Jurisdiction",
    COUNT(t.id) AS unmapped_txn_count
FROM "Vaults" v
LEFT JOIN settlement_transactions t ON t.vault_id = v."Id"
WHERE (t.gl_account IS NULL OR t.gl_account = '')
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days'
GROUP BY v."Id", v."VaultName", v."Currency", v."VaultType", v."Jurisdiction"
ORDER BY unmapped_txn_count DESC;

SELECT DISTINCT
    vault_id,
    currency,
    gl_account,
    bank_name,
    COUNT(*) AS usage_count
FROM settlement_transactions
WHERE gl_account IS NOT NULL 
  AND gl_account != ''
  AND status IN ('posted', 'completed', 'settled')
GROUP BY vault_id, currency, gl_account, bank_name
ORDER BY usage_count DESC
LIMIT 50;
