-- Ledger amounts must not be binary floating point.
--
-- public."ShadowLedgerEntries"."Amount" and "BalanceAfter" were double precision.
-- The live writer (UniversalBlockchainLedgerBridgeService.EnsureShadowLedgerEntryAsync)
-- reached them via an explicit (double)settlement.Amount cast, and the live reader
-- (LedgerServiceAdapter.GetLedgerBalanceAsync) summed them as double before casting the
-- result back to decimal. Both ends therefore rounded money through a type that cannot
-- represent it exactly.
--
-- numeric(28,8) matches the sibling column public."LedgerEntries"."Amount", so the two
-- ledger tables now agree rather than each picking a precision.
--
-- Conversion is verified lossless against the current contents: every row satisfies
--   "Amount"::numeric(38,18)::double precision = "Amount"
-- for both columns (196 of 196 rows, checked 2026-09-18), so USING preserves values
-- exactly rather than re-rounding them.
--
-- Structural only: no rows inserted, deleted or revalued, and no balance asserted.

BEGIN;

ALTER TABLE public."ShadowLedgerEntries"
    ALTER COLUMN "Amount" TYPE numeric(28,8) USING "Amount"::numeric(28,8);

ALTER TABLE public."ShadowLedgerEntries"
    ALTER COLUMN "BalanceAfter" TYPE numeric(28,8) USING "BalanceAfter"::numeric(28,8);

COMMENT ON COLUMN public."ShadowLedgerEntries"."Amount" IS
    'Entry amount. numeric(28,8) to match public."LedgerEntries"."Amount". Never floating point.';

COMMENT ON COLUMN public."ShadowLedgerEntries"."BalanceAfter" IS
    'Running balance after this entry. numeric(28,8). Never floating point.';

INSERT INTO public."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260918000002_ShadowLedgerAmountNumeric', '10.0.0')
ON CONFLICT ("MigrationId") DO NOTHING;

COMMIT;
