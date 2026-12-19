<<<<<<< origin/main

SELECT
    t.id,
    t.payment_id AS external_id,
    t.vault_id AS account_id,
    t.gl_posted,
    t.currency,
    t.amount,
    t.status,
    t.bank_name,
    t.bank_bic,
    t.created_at
FROM settlement_transactions t
WHERE t.gl_posted = false
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days'
ORDER BY t.created_at DESC;

SELECT
    vault_id,
    currency,
    COUNT(*) AS unmapped_count,
    SUM(amount) AS total_amount,
    bank_name,
    bank_bic
FROM settlement_transactions
WHERE gl_posted = false
  AND status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
GROUP BY vault_id, currency, bank_name, bank_bic
ORDER BY unmapped_count DESC;

SELECT
    vault_id,
    currency,
    COUNT(*) AS not_posted_count,
    SUM(amount) AS total_amount,
    bank_name
FROM settlement_transactions
WHERE gl_posted = false
  AND status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
GROUP BY vault_id, currency, bank_name
ORDER BY not_posted_count DESC
LIMIT 50;
=======

SELECT
    t.id,
    t.payment_id AS external_id,
    t.vault_id AS account_id,
    t.gl_posted,
    t.currency,
    t.amount,
    t.status,
    t.bank_name,
    t.bank_bic,
    t.created_at
FROM settlement_transactions t
WHERE t.gl_posted = false
  AND t.status NOT IN ('posted', 'completed', 'settled')
  AND t.created_at >= NOW() - INTERVAL '180 days'
ORDER BY t.created_at DESC;

SELECT
    vault_id,
    currency,
    COUNT(*) AS unmapped_count,
    SUM(amount) AS total_amount,
    bank_name,
    bank_bic
FROM settlement_transactions
WHERE gl_posted = false
  AND status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
GROUP BY vault_id, currency, bank_name, bank_bic
ORDER BY unmapped_count DESC;

SELECT
    vault_id,
    currency,
    COUNT(*) AS not_posted_count,
    SUM(amount) AS total_amount,
    bank_name
FROM settlement_transactions
WHERE gl_posted = false
  AND status NOT IN ('posted', 'completed', 'settled')
  AND created_at >= NOW() - INTERVAL '180 days'
GROUP BY vault_id, currency, bank_name
ORDER BY not_posted_count DESC
LIMIT 50;
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
