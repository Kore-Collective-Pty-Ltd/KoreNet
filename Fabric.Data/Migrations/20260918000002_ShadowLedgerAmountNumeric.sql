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
-- Conversion is verified lossless against the current contents: every row round-trips
-- through the target type itself, "Amount"::numeric(28,8)::double precision = "Amount",
-- for both columns (196 of 196 rows, re-checked 2026-09-19). The earlier note recorded a
-- numeric(38,18) round-trip, which is a weaker claim: it cannot detect a value carrying
-- more than 8 decimal places, and that is precisely what this migration would re-round.
--
-- The check below re-runs that proof inside the same transaction, so the guarantee holds
-- against the data present when this is applied rather than when it was written.
--
-- Structural only: no rows inserted, deleted or revalued, and no balance asserted.

BEGIN;

DO $$
DECLARE
    imprecise bigint;
BEGIN
    SELECT count(*) INTO imprecise
    FROM public."ShadowLedgerEntries"
    WHERE ("Amount" IS NOT NULL
           AND "Amount"::numeric(28,8)::double precision IS DISTINCT FROM "Amount")
       OR ("BalanceAfter" IS NOT NULL
           AND "BalanceAfter"::numeric(28,8)::double precision IS DISTINCT FROM "BalanceAfter");

    IF imprecise > 0 THEN
        RAISE EXCEPTION
            'Refusing to convert: % ledger row(s) hold a value numeric(28,8) cannot represent exactly',
            imprecise USING ERRCODE = '55000';
    END IF;
END $$;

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
