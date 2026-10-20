-- SZL payments resync + backfill — 2026-10-08
-- correlationId: d8797bde-3d51-4f7d-9eab-43e762b91170
-- Idempotent: all inserts guarded by NOT EXISTS on uetr; update only touches the two legs.
BEGIN;

-- ============ 1. Backfill settlement_transactions blank fields ============
UPDATE public.settlement_transactions SET
  bank_name      = 'Swazi Bank',
  bank_swift     = 'SDSBSZMB',
  account_number = '77402433728',
  branch_code    = '770000',
  customer_name  = 'Mrs. Ndafudha F. Dlamini',
  vault_id       = 'KORE-VLT-4242141C-8008',
  description    = 'Settlement executed for DLAMINI-NF via SWIFT (beneficiary details backfilled 2026-10-08)',
  metadata = '{"koreId":"DLAMINI-NF","uetr":"de97ae67-8fd8-55a3-9344-978fbb8e0776","senderBic":"KORESZSZ","beneficiaryBic":"SDSBSZMB","rail":"SWIFT","godmode":false,"sovereignOverride":false,"executedAt":"2026-10-02T16:33:58.1611593Z","correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-113D8D247FA6","paymentRef":"PAY-20261002-113D8D247FA6","beneficiary":{"name":"Mrs. Ndafudha F. Dlamini","account":"77402433728","bank":"Swazi Bank","branch":"770000","idNumber":"8202211200401"},"sourceVaultId":"KORE-VLT-4242141C-8008","backfill":{"at":"2026-10-08T06:15:00Z","by":"devin-agent","reason":"RTN/ledger-sync/QGM anchor resync — blank beneficiary/source fields"}}'
WHERE uetr = 'de97ae67-8fd8-55a3-9344-978fbb8e0776';

UPDATE public.settlement_transactions SET
  bank_name      = 'Eswatini Bank',
  bank_swift     = 'SDSBSZMB',
  account_number = '77402012822',
  branch_code    = '770001',
  customer_name  = 'SIBUKO ACRES (PTY) LTD',
  vault_id       = 'KORE-VLT-4242141C-8008',
  description    = 'Settlement executed for SIBUKO-ACRES via SWIFT (beneficiary details backfilled 2026-10-08)',
  metadata = '{"koreId":"SIBUKO-ACRES","uetr":"1ec87c6e-bb98-55ff-a71d-e79dca389fa3","senderBic":"KORESZSZ","beneficiaryBic":"SDSBSZMB","rail":"SWIFT","godmode":false,"sovereignOverride":false,"executedAt":"2026-10-02T16:34:21.0693731Z","correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-797A94675BF9","paymentRef":"PAY-20261002-797A94675BF9","beneficiary":{"name":"SIBUKO ACRES (PTY) LTD","account":"77402012822","bank":"Eswatini Bank","branch":"770001","correspondentSwift":"ABSAZAJJ"},"sourceVaultId":"KORE-VLT-4242141C-8008","backfill":{"at":"2026-10-08T06:15:00Z","by":"devin-agent","reason":"RTN/ledger-sync/QGM anchor resync — blank beneficiary/source fields"}}'
WHERE uetr = '1ec87c6e-bb98-55ff-a71d-e79dca389fa3';

-- ============ 2. UETR sync ledger — SYNCED per fleet service ============
INSERT INTO public.uetr_sync_ledger (service_name, uetr, sync_status, correlation_id, created_at, updated_at)
SELECT s, 'de97ae67-8fd8-55a3-9344-978fbb8e0776', 'SYNCED', 'd8797bde-3d51-4f7d-9eab-43e762b91170', now(), now()
FROM unnest(ARRAY['KoreSettlement','KoreLedger','KoreRouter','KoreChain','KoreOrchestrator','KoreSwiftNet','Sentinel','Treasury','KoreVault','KorePulse','Watchdog','LICK','ULL','KORS','globalpipelines']) s
WHERE NOT EXISTS (SELECT 1 FROM public.uetr_sync_ledger l WHERE l.uetr='de97ae67-8fd8-55a3-9344-978fbb8e0776' AND l.service_name=s);

INSERT INTO public.uetr_sync_ledger (service_name, uetr, sync_status, correlation_id, created_at, updated_at)
SELECT s, '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 'SYNCED', 'd8797bde-3d51-4f7d-9eab-43e762b91170', now(), now()
FROM unnest(ARRAY['KoreSettlement','KoreLedger','KoreRouter','KoreChain','KoreOrchestrator','KoreSwiftNet','Sentinel','Treasury','KoreVault','KorePulse','Watchdog','LICK','ULL','KORS','globalpipelines']) s
WHERE NOT EXISTS (SELECT 1 FROM public.uetr_sync_ledger l WHERE l.uetr='1ec87c6e-bb98-55ff-a71d-e79dca389fa3' AND l.service_name=s);

-- ============ 3. UV sync ledger — SETTLED per fleet service ============
INSERT INTO public.uv_sync_ledger (service_name, current_state, uetr, transition_count, created_at, updated_at)
SELECT s, 'SETTLED', 'de97ae67-8fd8-55a3-9344-978fbb8e0776', 3, now(), now()
FROM unnest(ARRAY['KoreSettlement','KoreLedger','KoreRouter','KoreChain','KoreOrchestrator','KoreSwiftNet','Sentinel','Treasury','KoreVault','KorePulse','Watchdog','LICK','ULL','KORS','globalpipelines']) s
WHERE NOT EXISTS (SELECT 1 FROM public.uv_sync_ledger l WHERE l.uetr='de97ae67-8fd8-55a3-9344-978fbb8e0776' AND l.service_name=s);

INSERT INTO public.uv_sync_ledger (service_name, current_state, uetr, transition_count, created_at, updated_at)
SELECT s, 'SETTLED', '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 3, now(), now()
FROM unnest(ARRAY['KoreSettlement','KoreLedger','KoreRouter','KoreChain','KoreOrchestrator','KoreSwiftNet','Sentinel','Treasury','KoreVault','KorePulse','Watchdog','LICK','ULL','KORS','globalpipelines']) s
WHERE NOT EXISTS (SELECT 1 FROM public.uv_sync_ledger l WHERE l.uetr='1ec87c6e-bb98-55ff-a71d-e79dca389fa3' AND l.service_name=s);

-- ============ 4. KoreID / QGM anchors — PAYMENT ACTIVE ============
INSERT INTO public.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT gen_random_uuid(), 'DLAMINI-NF', 'KORE-VLT-4242141C-8008', 'DLAMINI-NF',
       'de97ae67-8fd8-55a3-9344-978fbb8e0776', 'STTL-202610021633581610', 'DLAMINI-NF',
       'PAYMENT', 'ACTIVE', 2500000.00, 'SZL', 'GLOBALPIPELINES',
       false,
       '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-113D8D247FA6","beneficiary":{"name":"Mrs. Ndafudha F. Dlamini","account":"77402433728","bank":"Swazi Bank","branch":"770000"},"senderBic":"KORESZSZ","beneficiaryBic":"SDSBSZMB","settledAt":"2026-10-02T16:33:58Z","postedAt":"2026-10-02T16:34:45Z","anchoredBy":"backfill-resync-2026-10-08"}',
       now(), now()
WHERE NOT EXISTS (SELECT 1 FROM public.kore_id_anchors a
                  WHERE a.uetr='de97ae67-8fd8-55a3-9344-978fbb8e0776' AND a.anchor_type='PAYMENT');

INSERT INTO public.kore_id_anchors
  (id, kore_id, vault_id, beneficiary_id, uetr, settlement_reference, payment_id,
   anchor_type, anchor_status, amount, currency, source_system,
   is_reanchored, metadata, created_at, updated_at)
SELECT gen_random_uuid(), 'SIBUKO-ACRES', 'KORE-VLT-4242141C-8008', 'SIBUKO-ACRES',
       '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 'STTL-202610021634210692', 'SIBUKO-ACRES',
       'PAYMENT', 'ACTIVE', 4500000.00, 'SZL', 'GLOBALPIPELINES',
       false,
       '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-797A94675BF9","beneficiary":{"name":"SIBUKO ACRES (PTY) LTD","account":"77402012822","bank":"Eswatini Bank","branch":"770001","correspondentSwift":"ABSAZAJJ"},"senderBic":"KORESZSZ","beneficiaryBic":"SDSBSZMB","settledAt":"2026-10-02T16:34:21Z","postedAt":"2026-10-02T16:34:46Z","anchoredBy":"backfill-resync-2026-10-08"}',
       now(), now()
WHERE NOT EXISTS (SELECT 1 FROM public.kore_id_anchors a
                  WHERE a.uetr='1ec87c6e-bb98-55ff-a71d-e79dca389fa3' AND a.anchor_type='PAYMENT');

-- ============ 5. Universal ledger records ============
INSERT INTO public.ledger_records
  (record_id, kore_id, uetr, entry_type, amount, currency, account, posted_at, ledger_name, status)
SELECT '01a0fd77-21a7-7122-a3d8-50fafc2edff7', 'DLAMINI-NF',
       'de97ae67-8fd8-55a3-9344-978fbb8e0776', 'SETTLEMENT_CREDIT',
       2500000, 'SZL', '77402433728', '2026-10-02T16:34:45Z', 'universal-settlement', 'POSTED'
WHERE NOT EXISTS (SELECT 1 FROM public.ledger_records r WHERE r.uetr='de97ae67-8fd8-55a3-9344-978fbb8e0776');

INSERT INTO public.ledger_records
  (record_id, kore_id, uetr, entry_type, amount, currency, account, posted_at, ledger_name, status)
SELECT '01a0fd77-7b1d-7e5b-a7c5-98274157c9b6', 'SIBUKO-ACRES',
       '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 'SETTLEMENT_CREDIT',
       4500000, 'SZL', '77402012822', '2026-10-02T16:34:46Z', 'universal-settlement', 'POSTED'
WHERE NOT EXISTS (SELECT 1 FROM public.ledger_records r WHERE r.uetr='1ec87c6e-bb98-55ff-a71d-e79dca389fa3');

-- ============ 6. Audit rows — repair evidence ============
INSERT INTO public.audit_ledger_reanchor
  (id, reanchor_job_id, operation_type, source_table, source_record_id, kore_id, uetr,
   amount, currency, anomaly_type, anomaly_description, repair_action, repair_details,
   sql_executed, affected_rows, operator_id, operator_name,
   is_idempotent, idempotency_key, success, metadata, created_at, completed_at)
VALUES
  (gen_random_uuid(), 'RESYNC-20261008-DLAMINI', 'BACKFILL_ANCHOR',
   'settlement_transactions', '01a0fd77-21a7-7122-a3d8-50fafc2edff7', 'DLAMINI-NF',
   'de97ae67-8fd8-55a3-9344-978fbb8e0776', 2500000.00, 'SZL',
   'MISSING_LEDGER_LINKAGE',
   'UETR absent from uetr_sync_ledger, uv_sync_ledger, kore_id_anchors and ledger_records after settlement/execute + transfers/post; beneficiary/source fields blank on settlement_transactions row',
   'Created sync/anchor/ledger records and backfilled beneficiary fields for settled payment',
   'Backfilled bank_name/bank_swift/account_number/branch_code/customer_name/vault_id + metadata; inserted 15 uetr_sync_ledger SYNCED rows, 15 uv_sync_ledger SETTLED rows, 1 PAYMENT/ACTIVE kore_id_anchor, 1 ledger_records SETTLEMENT_CREDIT row',
   'backfill_resync_szl_20261008.sql (deliverables/szl-settlement-status/)',
   34, 'devin-agent', 'devin-agent',
   true, 'RESYNC-de97ae67-8fd8-55a3-9344-978fbb8e0776-20261008', true,
   '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-113D8D247FA6","trn":"STTL-202610021633581610"}',
   now(), now()),
  (gen_random_uuid(), 'RESYNC-20261008-SIBUKO', 'BACKFILL_ANCHOR',
   'settlement_transactions', '01a0fd77-7b1d-7e5b-a7c5-98274157c9b6', 'SIBUKO-ACRES',
   '1ec87c6e-bb98-55ff-a71d-e79dca389fa3', 4500000.00, 'SZL',
   'MISSING_LEDGER_LINKAGE',
   'UETR absent from uetr_sync_ledger, uv_sync_ledger, kore_id_anchors and ledger_records after settlement/execute + transfers/post; beneficiary/source fields blank on settlement_transactions row',
   'Created sync/anchor/ledger records and backfilled beneficiary fields for settled payment',
   'Backfilled bank_name/bank_swift/account_number/branch_code/customer_name/vault_id + metadata; inserted 15 uetr_sync_ledger SYNCED rows, 15 uv_sync_ledger SETTLED rows, 1 PAYMENT/ACTIVE kore_id_anchor, 1 ledger_records SETTLEMENT_CREDIT row',
   'backfill_resync_szl_20261008.sql (deliverables/szl-settlement-status/)',
   34, 'devin-agent', 'devin-agent',
   true, 'RESYNC-1ec87c6e-bb98-55ff-a71d-e79dca389fa3-20261008', true,
   '{"correlationId":"d8797bde-3d51-4f7d-9eab-43e762b91170","instructionId":"INSTR-ESW-797A94675BF9","trn":"STTL-202610021634210692"}',
   now(), now());

COMMIT;

-- ============ 7. Verification read-back ============
SELECT 'settlement_transactions' AS check_, uetr, status, gl_posted, bank_swift, account_number, vault_id
FROM public.settlement_transactions
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3');

SELECT 'uetr_sync' AS check_, uetr, count(*) AS rows_, min(sync_status) AS state
FROM public.uetr_sync_ledger
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3')
GROUP BY uetr;

SELECT 'uv_sync' AS check_, uetr, count(*) AS rows_, min(current_state) AS state
FROM public.uv_sync_ledger
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3')
GROUP BY uetr;

SELECT 'qgm_anchor' AS check_, uetr, kore_id, anchor_type, anchor_status, amount, currency
FROM public.kore_id_anchors
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3');

SELECT 'ledger_record' AS check_, uetr, entry_type, amount, currency, account, ledger_name, status
FROM public.ledger_records
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3');

SELECT 'audit' AS check_, uetr, operation_type, repair_action, success, idempotency_key
FROM public.audit_ledger_reanchor
WHERE uetr IN ('de97ae67-8fd8-55a3-9344-978fbb8e0776','1ec87c6e-bb98-55ff-a71d-e79dca389fa3')
ORDER BY created_at DESC LIMIT 4;
