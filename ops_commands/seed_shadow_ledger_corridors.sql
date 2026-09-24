-- Idempotent ShadowLedger seed for universal-ledger blockchain bridge corridors.
-- Run against korenet_fabric (Azure PostgreSQL). Safe to re-run.
--
-- Verify:
--   SELECT "KoreId", "EntryId", "CreatedAt"
--   FROM "ShadowLedgerEntries"
--   WHERE "KoreId" IN ('STANDBANK_ZAR_CORRIDOR','SBZAZAJJ_CORRIDOR','FIRNZAJJ_CORRIDOR')
--   ORDER BY "KoreId", "CreatedAt" DESC;

INSERT INTO "ShadowLedgerEntries" (
    "EntryId", "KoreId", "VaultId", "EntryType", "Amount", "Currency", "Direction",
    "CreatedAt", "PreviousEntryHash", "EntryHash", "BalanceAfter"
)
SELECT
    v.entry_id,
    v.kore_id,
    v.vault_id,
    'BRIDGE_SEED',
    0.0,
    'USD',
    'CREDIT',
    NOW() AT TIME ZONE 'UTC',
    NULL,
    encode(sha256(convert_to(v.entry_id || ':' || v.kore_id || ':0:USD:CREDIT', 'UTF8')), 'hex'),
    0.0
FROM (VALUES
    ('ULB-chasus33-corridor-seed01', 'CHASUS33_CORRIDOR', 'CHASUS33_CORRIDOR'),
    ('ULB-citius33-corridor-seed01', 'CITIUS33_CORRIDOR', 'CITIUS33_CORRIDOR'),
    ('ULB-hsbchkhh-corridor-seed01', 'HSBCHKHH_CORRIDOR', 'HSBCHKHH_CORRIDOR'),
    ('ULB-barcgb22-corridor-seed01', 'BARCGB22_CORRIDOR', 'BARCGB22_CORRIDOR'),
    ('ULB-bkchcnbj-corridor-seed01', 'BKCHCNBJ_CORRIDOR', 'BKCHCNBJ_CORRIDOR'),
    ('ULB-iveszajj-corridor-seed01', 'IVESZAJJ_CORRIDOR', 'IVESZAJJ_CORRIDOR'),
    ('ULB-standbank-zar-seed01', 'STANDBANK_ZAR_CORRIDOR', 'STANDBANK_ZAR_CORRIDOR'),
    ('ULB-sbzazajj-corridor-seed01', 'SBZAZAJJ_CORRIDOR', 'SBZAZAJJ_CORRIDOR'),
    ('ULB-cablzajj-corridor-seed01', 'CABLZAJJ_CORRIDOR', 'CABLZAJJ_CORRIDOR'),
    ('ULB-firnzajj-corridor-seed01', 'FIRNZAJJ_CORRIDOR', 'FIRNZAJJ_CORRIDOR'),
    ('ULB-absazajj-corridor-seed01', 'ABSAZAJJ_CORRIDOR', 'ABSAZAJJ_CORRIDOR'),
    ('ULB-eaboraed-corridor-seed01', 'EABORAED_CORRIDOR', 'EABORAED_CORRIDOR'),
    ('ULB-bpmoit22-corridor-seed01', 'BPMOIT22_CORRIDOR', 'BPMOIT22_CORRIDOR'),
    ('ULB-abngzajj-corridor-seed01', 'ABNGZAJJ_CORRIDOR', 'ABNGZAJJ_CORRIDOR'),
    ('ULB-sovereign-global-seed01', 'SOVEREIGN_GLOBAL', 'SOVEREIGN_GLOBAL'),
    ('ULB-epr-independent-9935070', 'EPR-INDEPENDENT-9935070B79', 'STANDBANK_ZAR_CORRIDOR'),
    ('ULB-epr-independent-2f2908', 'EPR-INDEPENDENT-2F2908DC16', 'STANDBANK_ZAR_CORRIDOR')
) AS v(entry_id, kore_id, vault_id)
WHERE NOT EXISTS (
    SELECT 1 FROM "ShadowLedgerEntries" s WHERE s."KoreId" = v.kore_id
);
