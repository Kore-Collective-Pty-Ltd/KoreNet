-- railsync.bank_vault_binding.currency widened char(3) -> varchar(8)
-- Reason: multi-currency nostro coverage bindings (e.g. USDT leg on the
-- Investec nostro node) cannot be represented in a 3-char ISO-only column.
-- Widening is lossless; existing 'ZAR' rows are unchanged.
-- Applied to korenet_fabric on 2026-09-26 as part of the KCSA/USDT -> Investec
-- nostro merge (PAIR-USDT-INVESTEC-NOSTRO-58486).
ALTER TABLE railsync.bank_vault_binding
    ALTER COLUMN currency TYPE character varying(8);
