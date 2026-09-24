-- Activate Investec debit CARD-INV-B4D5B202 (****6073) for bryan@korenet.cloud.
-- Idempotent: safe to re-run; preserves original ActivatedAt when already set.

UPDATE "CardRecords"
SET "CardholderEmail" = 'bryan@korenet.cloud',
    "Status" = 'ACTIVE',
    "ActivatedAt" = COALESCE("ActivatedAt", NOW() AT TIME ZONE 'utc'),
    "UpdatedAt" = NOW() AT TIME ZONE 'utc',
    "ThreeDSecureEnabled" = COALESCE("ThreeDSecureEnabled", TRUE)
WHERE "Id" = 'CARD-INV-B4D5B202';
