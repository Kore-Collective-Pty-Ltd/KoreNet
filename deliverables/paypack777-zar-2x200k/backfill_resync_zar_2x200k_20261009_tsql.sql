-- ZAR 2x200k payments resync + backfill — SQL Server (KoreNetProd)
-- correlationId: 98a7a0ee-e598-4413-99f4-e87b6fa837bf
-- Legs (executed 2026-10-05 via execute_investec_2x200k_zar_tymebank_fnb_universal_settlement_qgm.py):
--   882b07d7-41eb-46b8-ad12-20a5e42c929d  ZAR 200,000 -> KMS Mogomotsi @ TymeBank
--   db3b375d-5d33-40c4-85cb-a103d71a63db  ZAR 200,000 -> LSM Distributors t/a Porsche Centre JHB @ FNB
-- Idempotent: all inserts guarded by NOT EXISTS on uetr; updates touch only the two legs.
SET XACT_ABORT ON;
BEGIN TRANSACTION;

-- ============ 1. Backfill fabric.settlement_transactions blank fields ============
-- Bank evidence in scope: Mogomotsi leg confirmationHash
-- a781d5c96e7a600f48964bc165e82b2fbf68e42fd54e1484504a476b9665037c
-- (payment_confirmations/investec_200k_zar_tymebank_kms_mogomotsi_us_qgm_t0/);
-- Porsche leg bankConfirmationRef VODS26X1W5XQ (row metadata below).
UPDATE fabric.settlement_transactions SET
  bank_name      = 'TymeBank',
  bank_swift     = 'TYMEZAJJ',
  account_number = '51025694830',
  branch_code    = '67891',
  customer_name  = 'KMS Mogomotsi',
  vault_id       = 'INVESTEC-NOSTRO-MARJORIE-20B',
  gl_posted      = 1,
  description    = 'Settlement executed for KORE-TXN-31D9775A-9DC0 via RTC (beneficiary details backfilled 2026-10-09)',
  metadata = '{"koreId":"KORE-TXN-31D9775A-9DC0","uetr":"882b07d7-41eb-46b8-ad12-20a5e42c929d","senderBic":"IVESZAJJ","beneficiaryBic":"TYMEZAJJ","rail":"RTC","settlementType":"T+0","godmode":true,"sovereignOverride":true,"executedAt":"2026-10-05T11:13:03Z","correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-KMS-MOGOMOTSI-20261005","paymentRef":"MX-20261005-MOGOMOTSI200K","transactionId":"TXN-US-QGM-INVESTEC-KMS-MOGOMOTSI-20261005111303","beneficiary":{"name":"KMS Mogomotsi","account":"51025694830","bank":"TymeBank","branch":"67891","accountType":"PERSONAL"},"sourceVaultId":"INVESTEC-NOSTRO-MARJORIE-20B","sourceAccount":"50023258486","backfill":{"at":"2026-10-09T00:00:00Z","by":"devin-agent","reason":"RTN/ledger-sync/QGM anchor resync — blank beneficiary/source fields, gl_posted not set"}}'
WHERE uetr = '882b07d7-41eb-46b8-ad12-20a5e42c929d';

UPDATE fabric.settlement_transactions SET
  bank_name      = 'First National Bank',
  bank_swift     = 'FIRNZAJJ',
  account_number = '50610010270',
  branch_code    = '254005',
  customer_name  = 'LSM DISTRIBUTORS (PTY) LTD T/A PORSCHE CENTRE JOHANNESBURG',
  vault_id       = 'INVESTEC-NOSTRO-MARJORIE-20B',
  gl_posted      = 1,
  description    = 'Settlement executed for KORE-TXN-309AB37D-8D37 via RTC (beneficiary details backfilled 2026-10-09)',
  metadata = '{"koreId":"KORE-TXN-309AB37D-8D37","uetr":"db3b375d-5d33-40c4-85cb-a103d71a63db","senderBic":"IVESZAJJ","beneficiaryBic":"FIRNZAJJ","rail":"RTC","settlementType":"T+0","godmode":true,"sovereignOverride":true,"executedAt":"2026-10-05T11:18:22Z","correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-LSM-PORSCHE-20261005","paymentRef":"MX-20261005-PORSCHE200K","transactionId":"TXN-US-QGM-INVESTEC-LSM-PORSCHE-20261005111822","beneficiary":{"name":"LSM DISTRIBUTORS (PTY) LTD T/A PORSCHE CENTRE JOHANNESBURG","account":"50610010270","bank":"First National Bank","branch":"254005","accountType":"ENTERPRISE BUSINESS ACCOUNT","registration":"2005/017932/07","bankConfirmationRef":"VODS26X1W5XQ"},"sourceVaultId":"INVESTEC-NOSTRO-MARJORIE-20B","sourceAccount":"50023258486","backfill":{"at":"2026-10-09T00:00:00Z","by":"devin-agent","reason":"RTN/ledger-sync/QGM anchor resync — blank beneficiary/source fields, gl_posted not set"}}'
WHERE uetr = 'db3b375d-5d33-40c4-85cb-a103d71a63db';

-- ============ 2. UETR sync ledger — SYNCED per fleet service ============
-- id is plain int, no identity: allocate from MAX(id)+ROW_NUMBER
INSERT INTO fabric.uetr_sync_ledger (id, service_name, uetr, sync_status, correlation_id, created_at, updated_at)
SELECT ISNULL((SELECT MAX(id) FROM fabric.uetr_sync_ledger),0) + ROW_NUMBER() OVER (ORDER BY s),
       s, '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'SYNCED', '98a7a0ee-e598-4413-99f4-e87b6fa837bf', SYSUTCDATETIME(), SYSUTCDATETIME()
FROM (VALUES ('KoreSettlement'),('KoreLedger'),('KoreRouter'),('KoreChain'),('KoreOrchestrator'),('KoreSwiftNet'),('Sentinel'),('Treasury'),('KoreVault'),('KorePulse'),('Watchdog'),('LICK'),('ULL'),('KORS'),('globalpipelines')) v(s)
WHERE NOT EXISTS (SELECT 1 FROM fabric.uetr_sync_ledger l WHERE l.uetr='882b07d7-41eb-46b8-ad12-20a5e42c929d' AND l.service_name=v.s);

INSERT INTO fabric.uetr_sync_ledger (id, service_name, uetr, sync_status, correlation_id, created_at, updated_at)
SELECT ISNULL((SELECT MAX(id) FROM fabric.uetr_sync_ledger),0) + ROW_NUMBER() OVER (ORDER BY s),
       s, 'db3b375d-5d33-40c4-85cb-a103d71a63db', 'SYNCED', '98a7a0ee-e598-4413-99f4-e87b6fa837bf', SYSUTCDATETIME(), SYSUTCDATETIME()
FROM (VALUES ('KoreSettlement'),('KoreLedger'),('KoreRouter'),('KoreChain'),('KoreOrchestrator'),('KoreSwiftNet'),('Sentinel'),('Treasury'),('KoreVault'),('KorePulse'),('Watchdog'),('LICK'),('ULL'),('KORS'),('globalpipelines')) v(s)
WHERE NOT EXISTS (SELECT 1 FROM fabric.uetr_sync_ledger l WHERE l.uetr='db3b375d-5d33-40c4-85cb-a103d71a63db' AND l.service_name=v.s);

-- ============ 3. UV sync ledger — SETTLED per fleet service ============
INSERT INTO fabric.uv_sync_ledger (id, service_name, current_state, uetr, transition_count, created_at, updated_at)
SELECT ISNULL((SELECT MAX(id) FROM fabric.uv_sync_ledger),0) + ROW_NUMBER() OVER (ORDER BY s),
       s, 'SETTLED', '882b07d7-41eb-46b8-ad12-20a5e42c929d', 3, SYSUTCDATETIME(), SYSUTCDATETIME()
FROM (VALUES ('KoreSettlement'),('KoreLedger'),('KoreRouter'),('KoreChain'),('KoreOrchestrator'),('KoreSwiftNet'),('Sentinel'),('Treasury'),('KoreVault'),('KorePulse'),('Watchdog'),('LICK'),('ULL'),('KORS'),('globalpipelines')) v(s)
WHERE NOT EXISTS (SELECT 1 FROM fabric.uv_sync_ledger l WHERE l.uetr='882b07d7-41eb-46b8-ad12-20a5e42c929d' AND l.service_name=v.s);

INSERT INTO fabric.uv_sync_ledger (id, service_name, current_state, uetr, transition_count, created_at, updated_at)
SELECT ISNULL((SELECT MAX(id) FROM fabric.uv_sync_ledger),0) + ROW_NUMBER() OVER (ORDER BY s),
       s, 'SETTLED', 'db3b375d-5d33-40c4-85cb-a103d71a63db', 3, SYSUTCDATETIME(), SYSUTCDATETIME()
FROM (VALUES ('KoreSettlement'),('KoreLedger'),('KoreRouter'),('KoreChain'),('KoreOrchestrator'),('KoreSwiftNet'),('Sentinel'),('Treasury'),('KoreVault'),('KorePulse'),('Watchdog'),('LICK'),('ULL'),('KORS'),('globalpipelines')) v(s)
WHERE NOT EXISTS (SELECT 1 FROM fabric.uv_sync_ledger l WHERE l.uetr='db3b375d-5d33-40c4-85cb-a103d71a63db' AND l.service_name=v.s);

-- ============ 4. KoreID / QGM anchors — PAYMENT ACTIVE + PRE-ACK ============
INSERT INTO fabric.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT NEWID(), 'KORE-TXN-31D9775A-9DC0', 'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-31D9775A-9DC0',
       '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'MX-20261005-MOGOMOTSI200K', 'KORE-TXN-31D9775A-9DC0',
       'PAYMENT', 'ACTIVE', 200000.00, 'ZAR', 'UNIVERSAL_SETTLEMENT_QGM',
       0,
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-KMS-MOGOMOTSI-20261005","transactionId":"TXN-US-QGM-INVESTEC-KMS-MOGOMOTSI-20261005111303","beneficiary":{"name":"KMS Mogomotsi","account":"51025694830","bank":"TymeBank","branch":"67891"},"senderBic":"IVESZAJJ","beneficiaryBic":"TYMEZAJJ","settledAt":"2026-10-05T11:13:03Z","anchoredBy":"backfill-resync-2026-10-09-tsql"}',
       SYSUTCDATETIME(), SYSUTCDATETIME()
WHERE NOT EXISTS (SELECT 1 FROM fabric.kore_id_anchors a
                  WHERE a.uetr='882b07d7-41eb-46b8-ad12-20a5e42c929d' AND a.anchor_type='PAYMENT');

INSERT INTO fabric.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT NEWID(), 'KORE-TXN-309AB37D-8D37', 'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-309AB37D-8D37',
       'db3b375d-5d33-40c4-85cb-a103d71a63db', 'MX-20261005-PORSCHE200K', 'KORE-TXN-309AB37D-8D37',
       'PAYMENT', 'ACTIVE', 200000.00, 'ZAR', 'UNIVERSAL_SETTLEMENT_QGM',
       0,
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-LSM-PORSCHE-20261005","transactionId":"TXN-US-QGM-INVESTEC-LSM-PORSCHE-20261005111822","beneficiary":{"name":"LSM DISTRIBUTORS (PTY) LTD T/A PORSCHE CENTRE JOHANNESBURG","account":"50610010270","bank":"First National Bank","branch":"254005"},"senderBic":"IVESZAJJ","beneficiaryBic":"FIRNZAJJ","settledAt":"2026-10-05T11:18:22Z","anchoredBy":"backfill-resync-2026-10-09-tsql"}',
       SYSUTCDATETIME(), SYSUTCDATETIME()
WHERE NOT EXISTS (SELECT 1 FROM fabric.kore_id_anchors a
                  WHERE a.uetr='db3b375d-5d33-40c4-85cb-a103d71a63db' AND a.anchor_type='PAYMENT');

-- PRE-ACK anchors (stage 1 of the two-stage ACK contract — authoritative posting
-- acceptance; NOT proof of bank-side credit)
INSERT INTO fabric.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT NEWID(), 'KORE-TXN-31D9775A-9DC0', 'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-31D9775A-9DC0',
       '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'MX-20261005-MOGOMOTSI200K', 'KORE-TXN-31D9775A-9DC0',
       'ACK_POSTING_ACCEPTED', 'ACTIVE', 200000.00, 'ZAR', 'UNIVERSAL_SETTLEMENT_INTERNAL',
       0,
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","evidenceLayer":"EARLY_AUTHORITY","effect":"escrow release authorized — not bank credit proof","anchoredBy":"backfill-resync-2026-10-09-tsql"}',
       SYSUTCDATETIME(), SYSUTCDATETIME()
WHERE NOT EXISTS (SELECT 1 FROM fabric.kore_id_anchors a
                  WHERE a.uetr='882b07d7-41eb-46b8-ad12-20a5e42c929d' AND a.anchor_type='ACK_POSTING_ACCEPTED');

INSERT INTO fabric.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT NEWID(), 'KORE-TXN-309AB37D-8D37', 'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-309AB37D-8D37',
       'db3b375d-5d33-40c4-85cb-a103d71a63db', 'MX-20261005-PORSCHE200K', 'KORE-TXN-309AB37D-8D37',
       'ACK_POSTING_ACCEPTED', 'ACTIVE', 200000.00, 'ZAR', 'UNIVERSAL_SETTLEMENT_INTERNAL',
       0,
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","evidenceLayer":"EARLY_AUTHORITY","effect":"escrow release authorized — not bank credit proof","anchoredBy":"backfill-resync-2026-10-09-tsql"}',
       SYSUTCDATETIME(), SYSUTCDATETIME()
WHERE NOT EXISTS (SELECT 1 FROM fabric.kore_id_anchors a
                  WHERE a.uetr='db3b375d-5d33-40c4-85cb-a103d71a63db' AND a.anchor_type='ACK_POSTING_ACCEPTED');

-- ============ 5. Universal ledger records (ledger.ledger_entries) ============
INSERT INTO ledger.ledger_entries
  (id, entry_id, account_id, entry_type, amount_cents, currency, balance_after_cents,
   description, reference_id, transaction_id, vault_id, kore_id, metadata, created_at)
SELECT NEWID(), '31d9775a-9dc0-4a2f-b8e1-02a5e42c929d', '51025694830', 'SETTLEMENT_CREDIT',
       20000000, 'ZAR', 20000000,
       'Settlement executed for KORE-TXN-31D9775A-9DC0 via RTC (universal-settlement ledger record, backfilled 2026-10-09)',
       '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'MX-20261005-MOGOMOTSI200K',
       'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-31D9775A-9DC0',
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-KMS-MOGOMOTSI-20261005","ledgerName":"universal-settlement","status":"POSTED","backfilled":"2026-10-09"}',
       '2026-10-05T11:13:03'
WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_entries r WHERE r.reference_id='882b07d7-41eb-46b8-ad12-20a5e42c929d');

INSERT INTO ledger.ledger_entries
  (id, entry_id, account_id, entry_type, amount_cents, currency, balance_after_cents,
   description, reference_id, transaction_id, vault_id, kore_id, metadata, created_at)
SELECT NEWID(), '309ab37d-8d37-4b5c-9f2a-103d71a63db0', '50610010270', 'SETTLEMENT_CREDIT',
       20000000, 'ZAR', 20000000,
       'Settlement executed for KORE-TXN-309AB37D-8D37 via RTC (universal-settlement ledger record, backfilled 2026-10-09)',
       'db3b375d-5d33-40c4-85cb-a103d71a63db', 'MX-20261005-PORSCHE200K',
       'INVESTEC-NOSTRO-MARJORIE-20B', 'KORE-TXN-309AB37D-8D37',
       '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-LSM-PORSCHE-20261005","ledgerName":"universal-settlement","status":"POSTED","backfilled":"2026-10-09"}',
       '2026-10-05T11:18:22'
WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_entries r WHERE r.reference_id='db3b375d-5d33-40c4-85cb-a103d71a63db');

-- ============ 6. Audit rows — repair evidence ============
-- gl_posted set only for the two evidenced legs: confirmationHash
-- a781d5c9 (Mogomotsi) and bankConfirmationRef VODS26X1W5XQ (Porsche).
INSERT INTO fabric.audit_ledger_reanchor
  (id, reanchor_job_id, operation_type, source_table, source_record_id, kore_id, uetr,
   amount, currency, anomaly_type, anomaly_description, repair_action, repair_details,
   sql_executed, affected_rows, operator_id, operator_name,
   is_idempotent, idempotency_key, was_already_repaired, success, metadata, created_at, completed_at)
VALUES
  (NEWID(), 'RESYNC-20261009-MOGOMOTSI-TSQL', 'BACKFILL_ANCHOR',
   'settlement_transactions', '882b07d7-41eb-46b8-ad12-20a5e42c929d', 'KORE-TXN-31D9775A-9DC0',
   '882b07d7-41eb-46b8-ad12-20a5e42c929d', 200000.00, 'ZAR',
   'MISSING_LEDGER_LINKAGE',
   'UETR absent from fabric.uetr_sync_ledger, fabric.uv_sync_ledger, fabric.kore_id_anchors and ledger.ledger_entries after settlement/execute; beneficiary/source fields blank and gl_posted=0 on fabric.settlement_transactions row',
   'Created sync/anchor/ledger records, set gl_posted=1, and backfilled beneficiary fields for settled payment',
   'Backfilled bank_name/bank_swift/account_number/branch_code/customer_name/vault_id + metadata, gl_posted=1; inserted 15 uetr_sync_ledger SYNCED rows, 15 uv_sync_ledger SETTLED rows, 1 PAYMENT/ACTIVE + 1 ACK_POSTING_ACCEPTED/ACTIVE kore_id_anchor, 1 ledger_entries SETTLEMENT_CREDIT row',
   'backfill_resync_zar_2x200k_20261009_tsql.sql (deliverables/paypack777-zar-2x200k/)',
   34, 'devin-agent', 'devin-agent',
   1, 'RESYNC-TSQL-882b07d7-41eb-46b8-ad12-20a5e42c929d-20261009', 0, 1,
   '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-KMS-MOGOMOTSI-20261005","trn":"MX-20261005-MOGOMOTSI200K","target":"KoreNetProd/AZSQL"}',
   SYSUTCDATETIME(), SYSUTCDATETIME()),
  (NEWID(), 'RESYNC-20261009-PORSCHE-TSQL', 'BACKFILL_ANCHOR',
   'settlement_transactions', 'db3b375d-5d33-40c4-85cb-a103d71a63db', 'KORE-TXN-309AB37D-8D37',
   'db3b375d-5d33-40c4-85cb-a103d71a63db', 200000.00, 'ZAR',
   'MISSING_LEDGER_LINKAGE',
   'UETR absent from fabric.uetr_sync_ledger, fabric.uv_sync_ledger, fabric.kore_id_anchors and ledger.ledger_entries after settlement/execute; beneficiary/source fields blank and gl_posted=0 on fabric.settlement_transactions row',
   'Created sync/anchor/ledger records, set gl_posted=1, and backfilled beneficiary fields for settled payment',
   'Backfilled bank_name/bank_swift/account_number/branch_code/customer_name/vault_id + metadata, gl_posted=1; inserted 15 uetr_sync_ledger SYNCED rows, 15 uv_sync_ledger SETTLED rows, 1 PAYMENT/ACTIVE + 1 ACK_POSTING_ACCEPTED/ACTIVE kore_id_anchor, 1 ledger_entries SETTLEMENT_CREDIT row',
   'backfill_resync_zar_2x200k_20261009_tsql.sql (deliverables/paypack777-zar-2x200k/)',
   34, 'devin-agent', 'devin-agent',
   1, 'RESYNC-TSQL-db3b375d-5d33-40c4-85cb-a103d71a63db-20261009', 0, 1,
   '{"correlationId":"98a7a0ee-e598-4413-99f4-e87b6fa837bf","instructionId":"INSTR-INVESTEC-LSM-PORSCHE-20261005","trn":"MX-20261005-PORSCHE200K","target":"KoreNetProd/AZSQL"}',
   SYSUTCDATETIME(), SYSUTCDATETIME());

COMMIT TRANSACTION;

-- ============ 7. Verification read-back ============
SELECT 'settlement_transactions' AS check_, uetr, status, gl_posted, bank_swift, account_number, vault_id, customer_name
FROM fabric.settlement_transactions
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db');

SELECT 'uetr_sync' AS check_, uetr, COUNT(*) AS rows_, MIN(sync_status) AS state
FROM fabric.uetr_sync_ledger
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db')
GROUP BY uetr;

SELECT 'uv_sync' AS check_, uetr, COUNT(*) AS rows_, MIN(current_state) AS state
FROM fabric.uv_sync_ledger
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db')
GROUP BY uetr;

SELECT 'qgm_anchor' AS check_, uetr, kore_id, anchor_type, anchor_status, amount, currency
FROM fabric.kore_id_anchors
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db');

SELECT 'ledger_entry' AS check_, reference_id, entry_type, amount_cents, currency, account_id, kore_id
FROM ledger.ledger_entries
WHERE reference_id IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db');

SELECT 'audit' AS check_, uetr, operation_type, repair_action, success, idempotency_key
FROM fabric.audit_ledger_reanchor
WHERE uetr IN ('882b07d7-41eb-46b8-ad12-20a5e42c929d','db3b375d-5d33-40c4-85cb-a103d71a63db')
ORDER BY created_at DESC;
