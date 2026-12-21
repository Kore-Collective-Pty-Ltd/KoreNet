-- Rollback for 007_crm_card_no_cvv_full_pan.sql.
-- Drops only the write-prevention constraints. Purged CVVs and truncated PANs
-- are intentionally unrecoverable and are not restored.

IF EXISTS (SELECT 1 FROM sys.check_constraints
           WHERE name = 'CK_crm_cards_no_cvv_full_pan'
             AND parent_object_id = OBJECT_ID('crm.crm_cards'))
    ALTER TABLE crm.crm_cards DROP CONSTRAINT CK_crm_cards_no_cvv_full_pan;

IF EXISTS (SELECT 1 FROM sys.check_constraints
           WHERE name = 'CK_crm_card_loads_no_cvv_full_pan'
             AND parent_object_id = OBJECT_ID('crm.crm_card_loads'))
    ALTER TABLE crm.crm_card_loads DROP CONSTRAINT CK_crm_card_loads_no_cvv_full_pan;
