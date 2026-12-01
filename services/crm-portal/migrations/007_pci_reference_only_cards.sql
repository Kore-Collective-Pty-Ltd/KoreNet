-- 007_pci_reference_only_cards.sql
-- PCI-DSS containment migration (publication checklist PUB-03/PUB-04).
--
-- Purpose: CRM becomes reference-only for card credentials.
--   1. Adds authority-reference columns (card_ref / card_token) to the card tables.
--   2. Purges stored plaintext PAN / CVV values — PCI 3.3 forbids CVV retention
--      post-authorization under any circumstances, and PAN must be unreadable
--      wherever stored. The columns remain (deprecated) for backward compatibility
--      but MUST stay NULL going forward; all writes are removed from the application.
--
-- The card control authority (KoreCard issuing service) is the only system that
-- ever sees a clear PAN; CRM stores only the authority card reference and the
-- irreversible network token.

-- ── crm_card_loads ──────────────────────────────────────────────────────────

IF COL_LENGTH('crm.crm_card_loads', 'card_ref') IS NULL
    ALTER TABLE crm.crm_card_loads ADD card_ref NVARCHAR(200) NULL;
IF COL_LENGTH('crm.crm_card_loads', 'card_token') IS NULL
    ALTER TABLE crm.crm_card_loads ADD card_token NVARCHAR(200) NULL;
IF COL_LENGTH('crm.crm_card_loads', 'card_bin') IS NULL
    ALTER TABLE crm.crm_card_loads ADD card_bin NVARCHAR(16) NULL;
IF COL_LENGTH('crm.crm_card_loads', 'card_last_four') IS NULL
    ALTER TABLE crm.crm_card_loads ADD card_last_four NVARCHAR(4) NULL;
GO

-- Purge plaintext credentials. Before wiping, preserve display-safe reference
-- data (bin + last-four) derived from the stored PAN.
UPDATE crm.crm_card_loads
SET card_bin = COALESCE(card_bin, LEFT(card_number, 6)),
    card_last_four = COALESCE(card_last_four, RIGHT(card_number, 4))
WHERE card_number IS NOT NULL;
GO

UPDATE crm.crm_card_loads SET card_number = NULL, card_cvv = NULL
WHERE card_number IS NOT NULL OR card_cvv IS NOT NULL;
GO

-- ── crm_cards ───────────────────────────────────────────────────────────────

IF COL_LENGTH('crm.crm_cards', 'card_ref') IS NULL
    ALTER TABLE crm.crm_cards ADD card_ref NVARCHAR(200) NULL;
IF COL_LENGTH('crm.crm_cards', 'card_token') IS NULL
    ALTER TABLE crm.crm_cards ADD card_token NVARCHAR(200) NULL;
GO

UPDATE crm.crm_cards
SET card_bin = COALESCE(card_bin, LEFT(card_number, 6)),
    last_four = COALESCE(last_four, RIGHT(card_number, 4))
WHERE card_number IS NOT NULL;
GO

UPDATE crm.crm_cards SET card_number = NULL, card_cvv = NULL
WHERE card_number IS NOT NULL OR card_cvv IS NOT NULL;
GO
