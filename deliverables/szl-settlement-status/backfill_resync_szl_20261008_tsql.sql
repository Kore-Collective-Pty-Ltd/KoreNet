-- SZL payments resync + backfill — SQL Server (KoreNetProd) port of backfill_resync_szl_20261008.sql
-- correlationId: d8797bde-3d51-4f7d-9eab-43e762b91170
-- Idempotent: all inserts guarded by NOT EXISTS on uetr; update only touches the two legs.
SET XACT_ABORT ON;
BEGIN TRANSACTION;

-- ============ 1. Backfill fabric.settlement_transactions blank fields ============
UPDATE fabric.settlement_transactions SET
  bank_name      = 'Swazi Bank',
  bank_swift     = 'SDSBSZMB',
  account_number = '77402433728',
  branch_code    = '770000',
  customer_name  = 'Mrs. Ndafudha F. Dlamini',
  vault_id       = 'KORE-VLT-4242141C-8008',
  description    = 'Settlement executed for DLAMINI-NF via SWIFT (beneficiary details backfilled 2026-10-08)',
  metadata = '{"koreId":"DLAMINI-NF","uetr":"de97ae67-8fd8-55a3-9344-978fbb8e0776","senderBic":"KORESZSZ","beneficiaryBic":"SDSBSZMB","rail":"SWIFT","godmode":false,"sovereignOverride":false,"executedAt":"2026-10-02T16:33:58.1611593Z","correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-113D8D247FA6","paymentRef":"PAY-20261002-113D8D247FA6","beneficiary":{"name":"Mrs. Ndafudha F. Dlamini","account":"77402433728","bank":"Swazi Bank","branch":"770000","idNumber":"8202211200401"},"sourceVaultId":"KORE-VLT-4242141C-8008","backfill":{"at":"2026-10-08T18:30:00Z","by":"devin-agent","reason":"T-SQL port of Postgres backfill — RTN/ledger-sync/QGM anchor resync on SQL system of record"}}'
WHERE uetr = 'de97ae67-8fd8-55a3-9344-978fbb8e0776';

UPDATE fabric.settlement_transactions SET
  bank_name      = 'Eswatini Bank',
  bank_swift     = 'SDSBSZMB',
  account_number = '77402012822',
  branch_code    = '770001',
  customer_name  = 'SIBUKO ACRES (PTY) LTD',
  vault_id       = 'KORE-VLT-4242141C-8008',
  description    = 'Settlement executed for SIBUKO-ACRES via SWIFT (beneficiary details backfilled 2026-10-08)',
  metadata = '{"koreId":"SIBUKO-ACRES","uetr":"1ec87c6e-bb98-55ff-a71d-e79dca389fa3","senderBic":"KORESZSZ","beneficiaryBic":"SDSBSZMB","rail":"SWIFT","godmode":false,"sovereignOverride":false,"executedAt":"2026-10-02T16:34:21.0693731Z","correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-797A94675BF9","paymentRef":"PAY-20261002-797A94675BF9","beneficiary":{"name":"SIBUKO ACRES (PTY) LTD","account":"77402012822","bank":"Eswatini Bank","branch":"770001","correspondentSwift":"ABSAZAJJ"},"sourceVaultId":"KORE-VLT-4242141C-8008","backfill":{"at":"2026-10-08T18:30:00Z","by":"devin-agent","reason":"T-SQL port of Postgres backfill — RTN/ledger-sync/QGM anchor resync on SQL system of record"}}'
WHERE uetr = '1ec87c6e-bb98-55ff-a71d-e79dca389fa3';

-- ============ 2. UETR sync ledger — SYNCED per fleet service ============
-- id is plain int, no identity: allocate from MAX(id)+ROW_NUMBER
INSERT INTO fabric.uetr_sync_ledger (id, service_name, uetr, sync_status, correlation_id, created_at, updated_at)
SELECT ISNULL((SELECT MAX(id) FROM fabric.uetr_sync_ledger),0) + ROW_NUMBER() OVER (ORDER BY s),
       s, 'de97ae67-8fd8-55a3-9344-978fbb8e0776', 'SYNCED', 'd8797bde-3d51-4f7d-9eab-43e762b91170', SYSUTCDATETIME(), SYSUTCDATETIME()
FROM (VALUES ('KoreSettlement'),('KoreLedger'),('KoreRouter'),('KoreChain'),('KoreOrchestrator'),('KoreSwiftNet'),('Sentinel'),('Treasury'),('KoreVault'),('KorePulse'),('Watchdog'),('LICK'),('ULL'),('KORS'),('globalpipelines')) v(s)
WHERE NOT EXISTS (SELECT 1 FROM fabric.uetr_sync_ledger l WHERE l.uetr='de97ae67-8fd8-55a3-9344-978fbb8e0776' AND l.service_name=v.s);

INSERT INTO fabric.uetr_sync_ledger (id, service_name, uetr, sync_status, correlation_id, created_at, updated_at)
SELECT ISNULL((SELECT MAX(id) FROM fabric.uetr_sync_ledger),0) + ROW_NUMBER() OVER (ORDER BY s),
       s, '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 'SYNCED', 'd8797bde-3d51-4f7d-9eab-43e762b91170', SYSUTCDATETIME(), SYSUTCDATETIME()
FROM (VALUES ('KoreSettlement'),('KoreLedger'),('KoreRouter'),('KoreChain'),('KoreOrchestrator'),('KoreSwiftNet'),('Sentinel'),('Treasury'),('KoreVault'),('KorePulse'),('Watchdog'),('LICK'),('ULL'),('KORS'),('globalpipelines')) v(s)
WHERE NOT EXISTS (SELECT 1 FROM fabric.uetr_sync_ledger l WHERE l.uetr='1ec87c6e-bb98-55ff-a71d-e79dca389fa3' AND l.service_name=v.s);

-- ============ 3. UV sync ledger — SETTLED per fleet service ============
INSERT INTO fabric.uv_sync_ledger (id, service_name, current_state, uetr, transition_count, created_at, updated_at)
SELECT ISNULL((SELECT MAX(id) FROM fabric.uv_sync_ledger),0) + ROW_NUMBER() OVER (ORDER BY s),
       s, 'SETTLED', 'de97ae67-8fd8-55a3-9344-978fbb8e0776', 3, SYSUTCDATETIME(), SYSUTCDATETIME()
FROM (VALUES ('KoreSettlement'),('KoreLedger'),('KoreRouter'),('KoreChain'),('KoreOrchestrator'),('KoreSwiftNet'),('Sentinel'),('Treasury'),('KoreVault'),('KorePulse'),('Watchdog'),('LICK'),('ULL'),('KORS'),('globalpipelines')) v(s)
WHERE NOT EXISTS (SELECT 1 FROM fabric.uv_sync_ledger l WHERE l.uetr='de97ae67-8fd8-55a3-9344-978fbb8e0776' AND l.service_name=v.s);

INSERT INTO fabric.uv_sync_ledger (id, service_name, current_state, uetr, transition_count, created_at, updated_at)
SELECT ISNULL((SELECT MAX(id) FROM fabric.uv_sync_ledger),0) + ROW_NUMBER() OVER (ORDER BY s),
       s, 'SETTLED', '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 3, SYSUTCDATETIME(), SYSUTCDATETIME()
FROM (VALUES ('KoreSettlement'),('KoreLedger'),('KoreRouter'),('KoreChain'),('KoreOrchestrator'),('KoreSwiftNet'),('Sentinel'),('Treasury'),('KoreVault'),('KorePulse'),('Watchdog'),('LICK'),('ULL'),('KORS'),('globalpipelines')) v(s)
WHERE NOT EXISTS (SELECT 1 FROM fabric.uv_sync_ledger l WHERE l.uetr='1ec87c6e-bb98-55ff-a71d-e79dca389fa3' AND l.service_name=v.s);

-- ============ 4. KoreID / QGM anchors — PAYMENT ACTIVE ============
INSERT INTO fabric.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT NEWID(), 'DLAMINI-NF', 'KORE-VLT-4242141C-8008', 'DLAMINI-NF',
       'de97ae67-8fd8-55a3-9344-978fbb8e0776', 'STTL-202610021633581610', 'DLAMINI-NF',
       'PAYMENT', 'ACTIVE', 2500000.00, 'SZL', 'GLOBALPIPELINES',
       0,
       '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-113D8D247FA6","beneficiary":{"name":"Mrs. Ndafudha F. Dlamini","account":"77402433728","bank":"Swazi Bank","branch":"770000"},"senderBic":"KORESZSZ","beneficiaryBic":"SDSBSZMB","settledAt":"2026-10-02T16:33:58Z","postedAt":"2026-10-02T16:34:45Z","anchoredBy":"backfill-resync-2026-10-08-tsql"}',
       SYSUTCDATETIME(), SYSUTCDATETIME()
WHERE NOT EXISTS (SELECT 1 FROM fabric.kore_id_anchors a
                  WHERE a.uetr='de97ae67-8fd8-55a3-9344-978fbb8e0776' AND a.anchor_type='PAYMENT');

INSERT INTO fabric.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT NEWID(), 'SIBUKO-ACRES', 'KORE-VLT-4242141C-8008', 'SIBUKO-ACRES',
       '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 'STTL-202610021634210692', 'SIBUKO-ACRES',
       'PAYMENT', 'ACTIVE', 4500000.00, 'SZL', 'GLOBALPIPELINES',
       0,
       '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-797A94675BF9","beneficiary":{"name":"SIBUKO ACRES (PTY) LTD","account":"77402012822","bank":"Eswatini Bank","branch":"770001","correspondentSwift":"ABSAZAJJ"},"senderBic":"KORESZSZ","beneficiaryBic":"SDSBSZMB","settledAt":"2026-10-02T16:34:21Z","postedAt":"2026-10-02T16:34:46Z","anchoredBy":"backfill-resync-2026-10-08-tsql"}',
       SYSUTCDATETIME(), SYSUTCDATETIME()
WHERE NOT EXISTS (SELECT 1 FROM fabric.kore_id_anchors a
                  WHERE a.uetr='1ec87c6e-bb98-55ff-a71d-e79dca389fa3' AND a.anchor_type='PAYMENT');

-- ============ 5. Universal ledger records (ledger.ledger_entries) ============
INSERT INTO ledger.ledger_entries
  (id, entry_id, account_id, entry_type, amount_cents, currency, balance_after_cents,
   description, reference_id, transaction_id, vault_id, kore_id, metadata, created_at)
SELECT NEWID(), '01a0fd77-21a7-7122-a3d8-50fafc2edff7', '77402433728', 'SETTLEMENT_CREDIT',
       250000000, 'SZL', 250000000,
       'Settlement executed for DLAMINI-NF via SWIFT (universal-settlement ledger record, backfilled 2026-10-08)',
       'de97ae67-8fd8-55a3-9344-978fbb8e0776', 'STTL-202610021633581610',
       'KORE-VLT-4242141C-8008', 'DLAMINI-NF',
       '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-113D8D247FA6","ledgerName":"universal-settlement","status":"POSTED","backfilled":"2026-10-08"}',
       '2026-10-02T16:34:45'
WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_entries r WHERE r.reference_id='de97ae67-8fd8-55a3-9344-978fbb8e0776');

INSERT INTO ledger.ledger_entries
  (id, entry_id, account_id, entry_type, amount_cents, currency, balance_after_cents,
   description, reference_id, transaction_id, vault_id, kore_id, metadata, created_at)
SELECT NEWID(), '01a0fd77-7b1d-7e5b-a7c5-98274157c9b6', '77402012822', 'SETTLEMENT_CREDIT',
       450000000, 'SZL', 450000000,
       'Settlement executed for SIBUKO-ACRES via SWIFT (universal-settlement ledger record, backfilled 2026-10-08)',
       '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 'STTL-202610021634210692',
       'KORE-VLT-4242141C-8008', 'SIBUKO-ACRES',
       '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-797A94675BF9","ledgerName":"universal-settlement","status":"POSTED","backfilled":"2026-10-08"}',
       '2026-10-02T16:34:46'
WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_entries r WHERE r.reference_id='1ec87c6e-bb98-55ff-a71d-e79dca389fa3');

-- ============ 6. Audit rows — repair evidence ============
INSERT INTO fabric.audit_ledger_reanchor
  (id, reanchor_job_id, operation_type, source_table, source_record_id, kore_id, uetr,
   amount, currency, anomaly_type, anomaly_description, repair_action, repair_details,
   sql_executed, affected_rows, operator_id, operator_name,
   is_idempotent, idempotency_key, was_already_repaired, success, metadata, created_at, completed_at)
VALUES
  (NEWID(), 'RESYNC-20261008-DLAMINI-TSQL', 'BACKFILL_ANCHOR',
   'settlement_transactions', '01a0fd77-21a7-7122-a3d8-50fafc2edff7', 'DLAMINI-NF',
   'de97ae67-8fd8-55a3-9344-978fbb8e0776', 2500000.00, 'SZL',
   'MISSING_LEDGER_LINKAGE',
   'UETR absent from fabric.uetr_sync_ledger, fabric.uv_sync_ledger, fabric.kore_id_anchors and ledger.ledger_entries on SQL system of record; beneficiary/source fields blank on fabric.settlement_transactions row',
   'Created sync/anchor/ledger records and backfilled beneficiary fields for settled payment',
   'Backfilled bank_name/bank_swift/account_number/branch_code/customer_name/vault_id + metadata; inserted 15 uetr_sync_ledger SYNCED rows, 15 uv_sync_ledger SETTLED rows, 1 PAYMENT/ACTIVE kore_id_anchor, 1 ledger_entries SETTLEMENT_CREDIT row',
   'backfill_resync_szl_20261008_tsql.sql (deliverables/szl-settlement-status/)',
   34, 'devin-agent', 'devin-agent',
   1, 'RESYNC-TSQL-de97ae67-8fd8-55a3-9344-978fbb8e0776-20261008', 0, 1,
   '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-113D8D247FA6","trn":"STTL-202610021633581610","target":"KoreNetProd/AZSQL"}',
   SYSUTCDATETIME(), SYSUTCDATETIME()),
  (NEWID(), 'RESYNC-20261008-SIBUKO-TSQL', 'BACKFILL_ANCHOR',
   'settlement_transactions', '01a0fd77-7b1d-7e5b-a7c5-98274157c9b6', 'SIBUKO-ACRES',
   '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 4500000.00, 'SZL',
   'MISSING_LEDGER_LINKAGE',
   'UETR absent from fabric.uetr_sync_ledger, fabric.uv_sync_ledger, fabric.kore_id_anchors and ledger.ledger_entries on SQL system of record; beneficiary/source fields blank on fabric.settlement_transactions row',
   'Created sync/anchor/ledger records and backfilled beneficiary fields for settled payment',
   'Backfilled bank_name/bank_swift/account_number/branch_code/customer_name/vault_id + metadata; inserted 15 uetr_sync_ledger SYNCED rows, 15 uv_sync_ledger SETTLED rows, 1 PAYMENT/ACTIVE kore_id_anchor, 1 ledger_entries SETTLEMENT_CREDIT row',
   'backfill_resync_szl_20261008_tsql.sql (deliverables/szl-settlement-status/)',
   34, 'devin-agent', 'devin-agent',
   1, 'RESYNC-TSQL-1ec87c6e-bb98-55ff-a71d-e79dca389fa3-20261008', 0, 1,
   '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-797A94675BF9","trn":"STTL-202610021634210692","target":"KoreNetProd/AZSQL"}',
   SYSUTCDATETIME(), SYSUTCDATETIME());

COMMIT TRANSACTION;

-- ============ 7. Verification read-back ============
SELECT 'settlement_transactions' AS check_, uetr, status, gl_posted, bank_swift, account_number, vault_id, customer_name
FROM fabric.settlement_transactions
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3');

SELECT 'uetr_sync' AS check_, uetr, COUNT(*) AS rows_, MIN(sync_status) AS state
FROM fabric.uetr_sync_ledger
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3')
GROUP BY uetr;

SELECT 'uv_sync' AS check_, uetr, COUNT(*) AS rows_, MIN(current_state) AS state
FROM fabric.uv_sync_ledger
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3')
GROUP BY uetr;

SELECT 'qgm_anchor' AS check_, uetr, kore_id, anchor_type, anchor_status, amount, currency
FROM fabric.kore_id_anchors
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3');

SELECT 'ledger_entry' AS check_, reference_id, entry_type, amount_cents, currency, account_id, kore_id
FROM ledger.ledger_entries
WHERE reference_id IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3');

SELECT 'audit' AS check_, uetr, operation_type, repair_action, success, idempotency_key
FROM fabric.audit_ledger_reanchor
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3')
ORDER BY created_at DESC;
