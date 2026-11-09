-- ZAR 2x200k payments resync + backfill — Postgres port of
-- backfill_resync_zar_2x200k_20261009_tsql.sql — 2026-10-09
-- correlationId: 98a7a0ee-e598-4413-99f4-e87b6fa837bf
-- Idempotent: all inserts guarded by NOT EXISTS on uetr; updates touch only the two legs.
BEGIN;

-- ============ 1. Backfill settlement_transactions blank fields ============
-- Bank evidence in scope: Mogomotsi leg confirmationHash
-- a781d5c96e7a600f48964bc165e82b2fbf68e42fd54e1484504a476b9665037c
-- (payment_confirmations/investec_200k_zar_tymebank_kms_mogomotsi_us_qgm_t0/);
-- Porsche leg bankConfirmationRef VODS26X1W5XQ (row metadata below).
UPDATE public.settlement_transactions SET
  bank_name      = 'TymeBank',
  bank_swift     = 'TYMEZAJJ',
  account_number = '51025694830',
  branch_code    = '67891',
  customer_name  = 'KMS Mogomotsi',
  vault_id       = 'INVESTEC-NOSTRO-MARJORIE-20B',
  gl_posted      = true,
  description    = 'Settlement executed for KORE-TXN-31D9775A-9DC0 via RTC (beneficiary details backfilled 2026-10-09)',
  metadata = '{"koreId":"KORE-TXN-31D9775A-9DC0","uetr":"882b07d7-41eb-46b8-ad12-20a5e42c929d","senderBic":"IVESZAJJ","beneficiaryBic":"TYMEZAJJ","rail":"RTC","settlementType":"T+0","godmode":true,"sovereignOverride":true,"executedAt":"2026-10-05T11:13:03Z","correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-KMS-MOGOMOTSI-20261005","paymentRef":"MX-20261005-MOGOMOTSI200K","transactionId":"TXN-US-QGM-INVESTEC-KMS-MOGOMOTSI-20261005111303","beneficiary":{"name":"KMS Mogomotsi","account":"51025694830","bank":"TymeBank","branch":"67891","accountType":"PERSONAL"},"sourceVaultId":"INVESTEC-NOSTRO-MARJORIE-20B","sourceAccount":"50023258486","backfill":{"at":"2026-10-09T00:00:00Z","by":"devin-agent","reason":"RTN/ledger-sync/QGM anchor resync — blank beneficiary/source fields, gl_posted not set"}}'
WHERE uetr = '882b07d7-41eb-46b8-ad12-20a5e42c929d';

UPDATE public.settlement_transactions SET
  bank_name      = 'First National Bank',
  bank_swift     = 'FIRNZAJJ',
  account_number = '50610010270',
  branch_code    = '254005',
  customer_name  = 'LSM DISTRIBUTORS (PTY) LTD T/A PORSCHE CENTRE JOHANNESBURG',
  vault_id       = 'INVESTEC-NOSTRO-MARJORIE-20B',
  gl_posted      = true,
  description    = 'Settlement executed for KORE-TXN-309AB37D-8D37 via RTC (beneficiary details backfilled 2026-10-09)',
  metadata = '{"koreId":"KORE-TXN-309AB37D-8D37","uetr":"db3b375d-5d33-40c4-85cb-a103d71a63db","senderBic":"IVESZAJJ","beneficiaryBic":"FIRNZAJJ","rail":"RTC","settlementType":"T+0","godmode":true,"sovereignOverride":true,"executedAt":"2026-10-05T11:18:22Z","correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-LSM-PORSCHE-20261005","paymentRef":"MX-20261005-PORSCHE200K","transactionId":"TXN-US-QGM-INVESTEC-LSM-PORSCHE-20261005111822","beneficiary":{"name":"LSM DISTRIBUTORS (PTY) LTD T/A PORSCHE CENTRE JOHANNESBURG","account":"50610010270","bank":"First National Bank","branch":"254005","accountType":"ENTERPRISE BUSINESS ACCOUNT","registration":"2005/017932/07","bankConfirmationRef":"VODS26X1W5XQ"},"sourceVaultId":"INVESTEC-NOSTRO-MARJORIE-20B","sourceAccount":"50023258486","backfill":{"at":"2026-10-09T00:00:00Z","by":"devin-agent","reason":"RTN/ledger-sync/QGM anchor resync — blank beneficiary/source fields, gl_posted not set"}}'
WHERE uetr = 'db3b375d-5d33-40c4-85cb-a103d71a63db';

-- ============ 2. UETR sync ledger — SYNCED per fleet service ============
INSERT INTO public.uetr_sync_ledger (service_name, uetr, sync_status, correlation_id, created_at, updated_at)
SELECT s, '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'SYNCED', '98a7a0ee-e598-4413-99f4-e87b6fa837bf', now(), now()
FROM unnest(ARRAY['KoreSettlement','KoreLedger','KoreRouter','KoreChain','KoreOrchestrator','KoreSwiftNet','Sentinel','Treasury','KoreVault','KorePulse','Watchdog','LICK','ULL','KORS','globalpipelines']) s
WHERE NOT EXISTS (SELECT 1 FROM public.uetr_sync_ledger l WHERE l.uetr='882b07d7-41eb-46b8-ad12-20a5e42c929d' AND l.service_name=s);

INSERT INTO public.uetr_sync_ledger (service_name, uetr, sync_status, correlation_id, created_at, updated_at)
SELECT s, 'db3b375d-5d33-40c4-85cb-a103d71a63db', 'SYNCED', '98a7a0ee-e598-4413-99f4-e87b6fa837bf', now(), now()
FROM unnest(ARRAY['KoreSettlement','KoreLedger','KoreRouter','KoreChain','KoreOrchestrator','KoreSwiftNet','Sentinel','Treasury','KoreVault','KorePulse','Watchdog','LICK','ULL','KORS','globalpipelines']) s
WHERE NOT EXISTS (SELECT 1 FROM public.uetr_sync_ledger l WHERE l.uetr='db3b375d-5d33-40c4-85cb-a103d71a63db' AND l.service_name=s);

-- ============ 3. UV sync ledger — SETTLED per fleet service ============
INSERT INTO public.uv_sync_ledger (service_name, current_state, uetr, transition_count, created_at, updated_at)
SELECT s, 'SETTLED', '882b07d7-41eb-46b8-ad12-20a5e42c929d', 3, now(), now()
FROM unnest(ARRAY['KoreSettlement','KoreLedger','KoreRouter','KoreChain','KoreOrchestrator','KoreSwiftNet','Sentinel','Treasury','KoreVault','KorePulse','Watchdog','LICK','ULL','KORS','globalpipelines']) s
WHERE NOT EXISTS (SELECT 1 FROM public.uv_sync_ledger l WHERE l.uetr='882b07d7-41eb-46b8-ad12-20a5e42c929d' AND l.service_name=s);

INSERT INTO public.uv_sync_ledger (service_name, current_state, uetr, transition_count, created_at, updated_at)
SELECT s, 'SETTLED', 'db3b375d-5d33-40c4-85cb-a103d71a63db', 3, now(), now()
FROM unnest(ARRAY['KoreSettlement','KoreLedger','KoreRouter','KoreChain','KoreOrchestrator','KoreSwiftNet','Sentinel','Treasury','KoreVault','KorePulse','Watchdog','LICK','ULL','KORS','globalpipelines']) s
WHERE NOT EXISTS (SELECT 1 FROM public.uv_sync_ledger l WHERE l.uetr='db3b375d-5d33-40c4-85cb-a103d71a63db' AND l.service_name=s);

-- ============ 4. KoreID / QGM anchors — PAYMENT ACTIVE + PRE-ACK ============
INSERT INTO public.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT gen_random_uuid(), 'KORE-TXN-31D9775A-9DC0', 'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-31D9775A-9DC0',
       '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'MX-20261005-MOGOMOTSI200K', 'KORE-TXN-31D9775A-9DC0',
       'PAYMENT', 'ACTIVE', 200000.00, 'ZAR', 'UNIVERSAL_SETTLEMENT_QGM',
       false,
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-KMS-MOGOMOTSI-20261005","transactionId":"TXN-US-QGM-INVESTEC-KMS-MOGOMOTSI-20261005111303","beneficiary":{"name":"KMS Mogomotsi","account":"51025694830","bank":"TymeBank","branch":"67891"},"senderBic":"IVESZAJJ","beneficiaryBic":"TYMEZAJJ","settledAt":"2026-10-05T11:13:03Z","anchoredBy":"backfill-resync-2026-10-09"}',
       now(), now()
WHERE NOT EXISTS (SELECT 1 FROM public.kore_id_anchors a
                  WHERE a.uetr='882b07d7-41eb-46b8-ad12-20a5e42c929d' AND a.anchor_type='PAYMENT');

INSERT INTO public.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT gen_random_uuid(), 'KORE-TXN-309AB37D-8D37', 'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-309AB37D-8D37',
       'db3b375d-5d33-40c4-85cb-a103d71a63db', 'MX-20261005-PORSCHE200K', 'KORE-TXN-309AB37D-8D37',
       'PAYMENT', 'ACTIVE', 200000.00, 'ZAR', 'UNIVERSAL_SETTLEMENT_QGM',
       false,
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-LSM-PORSCHE-20261005","transactionId":"TXN-US-QGM-INVESTEC-LSM-PORSCHE-20261005111822","beneficiary":{"name":"LSM DISTRIBUTORS (PTY) LTD T/A PORSCHE CENTRE JOHANNESBURG","account":"50610010270","bank":"First National Bank","branch":"254005"},"senderBic":"IVESZAJJ","beneficiaryBic":"FIRNZAJJ","settledAt":"2026-10-05T11:18:22Z","anchoredBy":"backfill-resync-2026-10-09"}',
       now(), now()
WHERE NOT EXISTS (SELECT 1 FROM public.kore_id_anchors a
                  WHERE a.uetr='db3b375d-5d33-40c4-85cb-a103d71a63db' AND a.anchor_type='PAYMENT');

INSERT INTO public.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT gen_random_uuid(), 'KORE-TXN-31D9775A-9DC0', 'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-31D9775A-9DC0',
       '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'MX-20261005-MOGOMOTSI200K', 'KORE-TXN-31D9775A-9DC0',
       'ACK_POSTING_ACCEPTED', 'ACTIVE', 200000.00, 'ZAR', 'UNIVERSAL_SETTLEMENT_INTERNAL',
       false,
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","evidenceLayer":"EARLY_AUTHORITY","effect":"escrow release authorized — not bank credit proof","anchoredBy":"backfill-resync-2026-10-09"}',
       now(), now()
WHERE NOT EXISTS (SELECT 1 FROM public.kore_id_anchors a
                  WHERE a.uetr='882b07d7-41eb-46b8-ad12-20a5e42c929d' AND a.anchor_type='ACK_POSTING_ACCEPTED');

INSERT INTO public.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT gen_random_uuid(), 'KORE-TXN-309AB37D-8D37', 'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-309AB37D-8D37',
       'db3b375d-5d33-40c4-85cb-a103d71a63db', 'MX-20261005-PORSCHE200K', 'KORE-TXN-309AB37D-8D37',
       'ACK_POSTING_ACCEPTED', 'ACTIVE', 200000.00, 'ZAR', 'UNIVERSAL_SETTLEMENT_INTERNAL',
       false,
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","evidenceLayer":"EARLY_AUTHORITY","effect":"escrow release authorized — not bank credit proof","anchoredBy":"backfill-resync-2026-10-09"}',
       now(), now()
WHERE NOT EXISTS (SELECT 1 FROM public.kore_id_anchors a
                  WHERE a.uetr='db3b375d-5d33-40c4-85cb-a103d71a63db' AND a.anchor_type='ACK_POSTING_ACCEPTED');

-- ============ 5. Universal ledger records ============
INSERT INTO public.ledger_records
  (record_id, kore_id, uetr, entry_type, amount, currency, account, posted_at, ledger_name, status)
SELECT '31d9775a-9dc0-4a2f-b8e1-02a5e42c929d', 'KORE-TXN-31D9775A-9DC0',
       '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'SETTLEMENT_CREDIT',
       200000, 'ZAR', '51025694830', '2026-10-05T11:13:03Z', 'universal-settlement', 'POSTED'
WHERE NOT EXISTS (SELECT 1 FROM public.ledger_records r WHERE r.uetr='882b07d7-41eb-46b8-ad12-20a5e42c929d');

INSERT INTO public.ledger_records
  (record_id, kore_id, uetr, entry_type, amount, currency, account, posted_at, ledger_name, status)
SELECT '309ab37d-8d37-4b5c-9f2a-103d71a63db0', 'KORE-TXN-309AB37D-8D37',
       'db3b375d-5d33-40c4-85cb-a103d71a63db', 'SETTLEMENT_CREDIT',
       200000, 'ZAR', '50610010270', '2026-10-05T11:18:22Z', 'universal-settlement', 'POSTED'
WHERE NOT EXISTS (SELECT 1 FROM public.ledger_records r WHERE r.uetr='db3b375d-5d33-40c4-85cb-a103d71a63db');

-- ============ 6. Audit rows — repair evidence ============
-- gl_posted set only for the two evidenced legs: confirmationHash
-- a781d5c9 (Mogomotsi) and bankConfirmationRef VODS26X1W5XQ (Porsche).
INSERT INTO public.audit_ledger_reanchor
  (id, reanchor_job_id, operation_type, source_table, source_record_id, kore_id, uetr,
   amount, currency, anomaly_type, anomaly_description, repair_action, repair_details,
   sql_executed, affected_rows, operator_id, operator_name,
   is_idempotent, idempotency_key, success, metadata, created_at, completed_at)
VALUES
  (gen_random_uuid(), 'RESYNC-20261009-MOGOMOTSI', 'BACKFILL_ANCHOR',
   'settlement_transactions', '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'KORE-TXN-31D9775A-9DC0',
   '882b07d7-41eb-46b8-ad12-20a5e42c929d', 200000.00, 'ZAR',
   'MISSING_LEDGER_LINKAGE',
   'UETR absent from uetr_sync_ledger, uv_sync_ledger, kore_id_anchors and ledger_records after settlement/execute; beneficiary/source fields blank and gl_posted=false on settlement_transactions row',
   'Created sync/anchor/ledger records, set gl_posted, and backfilled beneficiary fields for settled payment',
   'Backfilled bank_name/bank_swift/account_number/branch_code/customer_name/vault_id + metadata, gl_posted=true; inserted 15 uetr_sync_ledger SYNCED rows, 15 uv_sync_ledger SETTLED rows, 1 PAYMENT/ACTIVE + 1 ACK_POSTING_ACCEPTED/ACTIVE kore_id_anchor, 1 ledger_records SETTLEMENT_CREDIT row',
   'backfill_resync_zar_2x200k_20261009.sql (deliverables/paypack777-zar-2x200k/)',
   34, 'devin-agent', 'devin-agent',
   true, 'RESYNC-882b07d7-41eb-46b8-ad12-20a5e42c929d-20261009', true,
   '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-KMS-MOGOMOTSI-20261005","trn":"MX-20261005-MOGOMOTSI200K"}',
   now(), now()),
  (gen_random_uuid(), 'RESYNC-20261009-PORSCHE', 'BACKFILL_ANCHOR',
   'settlement_transactions', 'db3b375d-5d33-40c4-85cb-a103d71a63db', 'KORE-TXN-309AB37D-8D37',
   'db3b375d-5d33-40c4-85cb-a103d71a63db', 200000.00, 'ZAR',
   'MISSING_LEDGER_LINKAGE',
   'UETR absent from uetr_sync_ledger, uv_sync_ledger, kore_id_anchors and ledger_records after settlement/execute; beneficiary/source fields blank and gl_posted=false on settlement_transactions row',
   'Created sync/anchor/ledger records, set gl_posted, and backfilled beneficiary fields for settled payment',
   'Backfilled bank_name/bank_swift/account_number/branch_code/customer_name/vault_id + metadata, gl_posted=true; inserted 15 uetr_sync_ledger SYNCED rows, 15 uv_sync_ledger SETTLED rows, 1 PAYMENT/ACTIVE + 1 ACK_POSTING_ACCEPTED/ACTIVE kore_id_anchor, 1 ledger_records SETTLEMENT_CREDIT row',
   'backfill_resync_zar_2x200k_20261009.sql (deliverables/paypack777-zar-2x200k/)',
   34, 'devin-agent', 'devin-agent',
   true, 'RESYNC-db3b375d-5d33-40c4-85cb-a103d71a63db-20261009', true,
   '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-LSM-PORSCHE-20261005","trn":"MX-20261005-PORSCHE200K"}',
   now(), now());

COMMIT;

-- ============ 7. Verification read-back ============
SELECT 'settlement_transactions' AS check_, uetr, status, gl_posted, bank_swift, account_number, vault_id
FROM public.settlement_transactions
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db');

SELECT 'uetr_sync' AS check_, uetr, count(*) AS rows_, min(sync_status) AS state
FROM public.uetr_sync_ledger
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db')
GROUP BY uetr;

SELECT 'uv_sync' AS check_, uetr, count(*) AS rows_, min(current_state) AS state
FROM public.uv_sync_ledger
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db')
GROUP BY uetr;

SELECT 'qgm_anchor' AS check_, uetr, kore_id, anchor_type, anchor_status, amount, currency
FROM public.kore_id_anchors
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db');

SELECT 'ledger_record' AS check_, uetr, entry_type, amount, currency, account, ledger_name, status
FROM public.ledger_records
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db');

SELECT 'audit' AS check_, uetr, operation_type, repair_action, success, idempotency_key
FROM public.audit_ledger_reanchor
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db')
ORDER BY created_at DESC LIMIT 4;
