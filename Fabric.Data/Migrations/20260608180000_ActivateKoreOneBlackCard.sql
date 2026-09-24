-- Per-employee KoreOne card activation is handled by CRM
-- POST /api/payroll/cards/activate-sovereign-stack (crm_card_loads + CardRecords sync).
-- Do NOT blanket-update all KoreOne CardRecords to a single operator email.

-- Repair legacy mis-link: only restore Bryan's card if it was wrongly merged.
UPDATE "CardRecords"
SET "CardholderEmail" = 'bryan@korenet.cloud',
    "HolderKoreId" = 'bryan@korenet.cloud',
    "Status" = 'ACTIVE',
    "ActivatedAt" = COALESCE("ActivatedAt", NOW() AT TIME ZONE 'utc'),
    "UpdatedAt" = NOW() AT TIME ZONE 'utc'
WHERE "Id" = 'CARD-KORE-883CAD0C';
