-- 007_crm_card_no_cvv_full_pan.sql
-- PCI-DSS 3.3.2 / 3.4.1 containment for CRM card tables.
--
-- CVVs must never be retained, and card numbers may only be stored truncated
-- (first 6 + last 4). Masked values remain valid, so KoreOne card provisioning,
-- activation and push-to-card keep working; the CRM masks on write and this
-- migration enforces the rule in the database.
--
-- Step 1 purges any residual CVV and truncates any full PAN; step 2 adds CHECK
-- constraints that reject a CVV or a 13-19 digit PAN (spaces/dashes ignored).
-- Idempotent and atomic; safe to rerun.

SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE crm.crm_cards SET card_cvv = NULL WHERE card_cvv IS NOT NULL;
    UPDATE crm.crm_card_loads SET card_cvv = NULL WHERE card_cvv IS NOT NULL;

    UPDATE crm.crm_cards
    SET card_number = LEFT(n.pan, 6) + REPLICATE('*', LEN(n.pan) - 10) + RIGHT(n.pan, 4)
    FROM crm.crm_cards
    CROSS APPLY (SELECT REPLACE(REPLACE(card_number, ' ', ''), '-', '') AS pan) n
    WHERE n.pan NOT LIKE '%[^0-9]%' AND LEN(n.pan) BETWEEN 13 AND 19;

    UPDATE crm.crm_card_loads
    SET card_number = LEFT(n.pan, 6) + REPLICATE('*', LEN(n.pan) - 10) + RIGHT(n.pan, 4)
    FROM crm.crm_card_loads
    CROSS APPLY (SELECT REPLACE(REPLACE(card_number, ' ', ''), '-', '') AS pan) n
    WHERE n.pan NOT LIKE '%[^0-9]%' AND LEN(n.pan) BETWEEN 13 AND 19;

    IF NOT EXISTS (
        SELECT 1 FROM sys.check_constraints
        WHERE name = 'CK_crm_cards_no_cvv_full_pan'
          AND parent_object_id = OBJECT_ID('crm.crm_cards')
    )
        ALTER TABLE crm.crm_cards WITH CHECK
            ADD CONSTRAINT CK_crm_cards_no_cvv_full_pan CHECK (
                card_cvv IS NULL
                AND (
                    card_number IS NULL
                    OR REPLACE(REPLACE(card_number, ' ', ''), '-', '') LIKE '%[^0-9]%'
                    OR LEN(REPLACE(REPLACE(card_number, ' ', ''), '-', '')) NOT BETWEEN 13 AND 19
                )
            );

    IF NOT EXISTS (
        SELECT 1 FROM sys.check_constraints
        WHERE name = 'CK_crm_card_loads_no_cvv_full_pan'
          AND parent_object_id = OBJECT_ID('crm.crm_card_loads')
    )
        ALTER TABLE crm.crm_card_loads WITH CHECK
            ADD CONSTRAINT CK_crm_card_loads_no_cvv_full_pan CHECK (
                card_cvv IS NULL
                AND (
                    card_number IS NULL
                    OR REPLACE(REPLACE(card_number, ' ', ''), '-', '') LIKE '%[^0-9]%'
                    OR LEN(REPLACE(REPLACE(card_number, ' ', ''), '-', '')) NOT BETWEEN 13 AND 19
                )
            );

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
