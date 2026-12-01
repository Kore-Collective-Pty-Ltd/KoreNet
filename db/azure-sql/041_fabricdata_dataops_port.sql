-- 041_fabricdata_dataops_port.sql
-- T-SQL port of the data operations in the quarantined Fabric.Data PostgreSQL
-- migration lineage (WO-2026-1004 / carriedIntoCutover disposition: PORT).
--
-- Inventory finding: the earlier "~40 seed migrations" estimate was loose —
-- exactly FOUR pg lineage files contain data operations:
--   EF/PostgreSql/20251207040500_BackfillSettlementVaultIds      (UPDATE)
--   EF/PostgreSql/20260206223700_SeedJpmUsaFedOfacRestrictions   (44 InsertData)
--   EF/PostgreSql/20260914000001_RestoreVaultArrayNotNull        (UPDATE text[])
--   PostgreSql/20260507000001_VaultReservationV2                 (UPDATE x3 + seed)
-- The *.sql siblings under Migrations/EF/ are ALSO pg-dialect (NOW(), quoted
-- identifiers, IF NOT EXISTS) — they are NOT T-SQL delegates.
--
-- Section A: reference-data seed — required on ANY bootstrap path that does
--            not copy pg table contents (fresh deploys, rehearsal/demo DBs).
-- Section B: conditional backfills — no-ops on a data-copy cutover (source
--            rows arrive already backfilled); retained so a schema-only
--            bootstrap still reaches the same logical end state.
--
-- Idempotent: every statement is existence-guarded. Safe to re-apply.

SET NOCOUNT ON;


-- ============ Section A: reference data (always applicable) ============

-- SeedJpmUsaFedOfacRestrictions -> fabric.regulatory_restrictions (44 rows)

IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'BWM-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'JPM-REG-2026-BWM001' OR ([regulatory_reference] IS NULL AND N'JPM-REG-2026-BWM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'BWM-001', N'REGULATORY_HOLD', N'Fedwire IMAD/OMAD direction channel block - high-value transfer pattern analysis', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-REG-2026-BWM001', N'IMAD-20260206-BWM001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KC-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'JPM-REG-2026-KC001' OR ([regulatory_reference] IS NULL AND N'JPM-REG-2026-KC001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'KC-001', N'REGULATORY_HOLD', N'Cross-border correspondent banking review - USD clearing channel', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-REG-2026-KC001', N'IMAD-20260206-KC001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KORENET-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'JPM-REG-2026-KORENET001' OR ([regulatory_reference] IS NULL AND N'JPM-REG-2026-KORENET001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'KORENET-001', N'REGULATORY_HOLD', N'Payment system operator review - Fedwire access and CHIPS clearing', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-REG-2026-KORENET001', N'IMAD-20260206-KORENET001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KORECHAIN-001' AND [restriction_type] = N'SETTLEMENT_BLOCK'
      AND ([regulatory_reference] = N'JPM-OCC-2026-KORECHAIN001' OR ([regulatory_reference] IS NULL AND N'JPM-OCC-2026-KORECHAIN001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'KORECHAIN-001', N'SETTLEMENT_BLOCK', N'Digital asset custody settlement block - OCC compliance review', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-OCC-2026-KORECHAIN001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'AM-001' AND [restriction_type] = N'TREASURY_RESTRICTION'
      AND ([regulatory_reference] = N'JPM-TREAS-2026-AM001' OR ([regulatory_reference] IS NULL AND N'JPM-TREAS-2026-AM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'AM-001', N'TREASURY_RESTRICTION', N'Treasury operations review - high-value USD wire pattern', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-TREAS-2026-AM001', N'IMAD-20260206-AM001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'4ONE7-001' AND [restriction_type] = N'AML_HOLD'
      AND ([regulatory_reference] = N'JPM-AML-2026-4ONE7001' OR ([regulatory_reference] IS NULL AND N'JPM-AML-2026-4ONE7001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'4ONE7-001', N'AML_HOLD', N'Corporate AML review - holding company USD transactions', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-AML-2026-4ONE7001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'BFJ-001' AND [restriction_type] = N'AML_HOLD'
      AND ([regulatory_reference] = N'JPM-AML-2026-BFJ001' OR ([regulatory_reference] IS NULL AND N'JPM-AML-2026-BFJ001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'BFJ-001', N'AML_HOLD', N'Corporate AML review - consulting services USD flows', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-AML-2026-BFJ001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'PM-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = N'JPM-PEP-2026-PM001' OR ([regulatory_reference] IS NULL AND N'JPM-PEP-2026-PM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'PM-001', N'SANCTIONS_HOLD', N'PEP screening - foreign prominent public figure USD account review', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-PEP-2026-PM001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'CR-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = N'JPM-PEP-2026-CR001' OR ([regulatory_reference] IS NULL AND N'JPM-PEP-2026-CR001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'CR-001', N'SANCTIONS_HOLD', N'PEP screening - Head of State USD account review', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-PEP-2026-CR001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'EN-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = N'JPM-PEP-2026-EN001' OR ([regulatory_reference] IS NULL AND N'JPM-PEP-2026-EN001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'EN-001', N'SANCTIONS_HOLD', N'PEP screening - Central Bank Official USD account review', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-PEP-2026-EN001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'LK-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = N'JPM-PEP-2026-LK001' OR ([regulatory_reference] IS NULL AND N'JPM-PEP-2026-LK001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'LK-001', N'SANCTIONS_HOLD', N'PEP screening - Governor USD account review', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-PEP-2026-LK001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'EDG-001' AND [restriction_type] = N'SOFT_LOCK'
      AND ([regulatory_reference] = N'JPM-FW-2026-EDG001' OR ([regulatory_reference] IS NULL AND N'JPM-FW-2026-EDG001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'EDG-001', N'SOFT_LOCK', N'Fedwire direction channel review - cross-border transfer pattern', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-FW-2026-EDG001', N'IMAD-20260206-EDG001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'DT-001' AND [restriction_type] = N'SOFT_LOCK'
      AND ([regulatory_reference] = N'JPM-FW-2026-DT001' OR ([regulatory_reference] IS NULL AND N'JPM-FW-2026-DT001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'DT-001', N'SOFT_LOCK', N'Fedwire direction channel review - cross-border transfer pattern', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-FW-2026-DT001', N'IMAD-20260206-DT001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'MP-001' AND [restriction_type] = N'SOFT_LOCK'
      AND ([regulatory_reference] = N'JPM-FW-2026-MP001' OR ([regulatory_reference] IS NULL AND N'JPM-FW-2026-MP001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'MP-001', N'SOFT_LOCK', N'Fedwire direction channel review - cross-border transfer pattern', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-FW-2026-MP001', N'IMAD-20260206-MP001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'PS-001' AND [restriction_type] = N'SOFT_LOCK'
      AND ([regulatory_reference] = N'JPM-FW-2026-PS001' OR ([regulatory_reference] IS NULL AND N'JPM-FW-2026-PS001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'PS-001', N'SOFT_LOCK', N'Fedwire direction channel review - cross-border transfer pattern', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-FW-2026-PS001', N'IMAD-20260206-PS001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'JL-001' AND [restriction_type] = N'SOFT_LOCK'
      AND ([regulatory_reference] = N'JPM-FW-2026-JL001' OR ([regulatory_reference] IS NULL AND N'JPM-FW-2026-JL001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'JL-001', N'SOFT_LOCK', N'Fedwire direction channel review - logistics transaction pattern', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-FW-2026-JL001', N'IMAD-20260206-JL001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'FVH-001' AND [restriction_type] = N'SOFT_LOCK'
      AND ([regulatory_reference] = N'JPM-FW-2026-FVH001' OR ([regulatory_reference] IS NULL AND N'JPM-FW-2026-FVH001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'FVH-001', N'SOFT_LOCK', N'Fedwire direction channel review - cross-border transfer pattern', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-FW-2026-FVH001', N'IMAD-20260206-FVH001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'TMM-001' AND [restriction_type] = N'SOFT_LOCK'
      AND ([regulatory_reference] = N'JPM-FW-2026-TMM001' OR ([regulatory_reference] IS NULL AND N'JPM-FW-2026-TMM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'TMM-001', N'SOFT_LOCK', N'Fedwire direction channel review - cross-border transfer pattern', '2026-02-06T22:37:00Z', N'JPM_DATASTORE', 1, N'JPM-FW-2026-TMM001', N'IMAD-20260206-TMM001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'BWM-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'FED-REG-2026-BWM001' OR ([regulatory_reference] IS NULL AND N'FED-REG-2026-BWM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'BWM-001', N'REGULATORY_HOLD', N'Federal Reserve cross-border wire review - high-value transfers flagged', '2026-02-06T22:37:00Z', N'FED_DATASTORE', 1, N'FED-REG-2026-BWM001', N'OMAD-20260206-BWM001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'AM-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'FED-REG-2026-AM001' OR ([regulatory_reference] IS NULL AND N'FED-REG-2026-AM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'AM-001', N'REGULATORY_HOLD', N'Federal Reserve USD clearing review - treasury operations', '2026-02-06T22:37:00Z', N'FED_DATASTORE', 1, N'FED-REG-2026-AM001', N'OMAD-20260206-AM001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'4ONE7-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'FED-REG-2026-4ONE7001' OR ([regulatory_reference] IS NULL AND N'FED-REG-2026-4ONE7001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'4ONE7-001', N'REGULATORY_HOLD', N'Federal Reserve corporate review - holding company Fedwire access', '2026-02-06T22:37:00Z', N'FED_DATASTORE', 1, N'FED-REG-2026-4ONE7001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'BFJ-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'FED-REG-2026-BFJ001' OR ([regulatory_reference] IS NULL AND N'FED-REG-2026-BFJ001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'BFJ-001', N'REGULATORY_HOLD', N'Federal Reserve corporate review - consulting services Fedwire access', '2026-02-06T22:37:00Z', N'FED_DATASTORE', 1, N'FED-REG-2026-BFJ001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KORECHAIN-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'FED-REG-2026-KORECHAIN001' OR ([regulatory_reference] IS NULL AND N'FED-REG-2026-KORECHAIN001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'KORECHAIN-001', N'REGULATORY_HOLD', N'Federal Reserve digital asset service provider review - CHIPS access', '2026-02-06T22:37:00Z', N'FED_DATASTORE', 1, N'FED-REG-2026-KORECHAIN001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'PM-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'FED-PEP-2026-PM001' OR ([regulatory_reference] IS NULL AND N'FED-PEP-2026-PM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'PM-001', N'REGULATORY_HOLD', N'Federal Reserve PEP review - foreign prominent public figure', '2026-02-06T22:37:00Z', N'FED_DATASTORE', 1, N'FED-PEP-2026-PM001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'CR-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'FED-PEP-2026-CR001' OR ([regulatory_reference] IS NULL AND N'FED-PEP-2026-CR001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference], [fedwire_ref])
VALUES (NEWID(), N'CR-001', N'REGULATORY_HOLD', N'Federal Reserve PEP review - Head of State', '2026-02-06T22:37:00Z', N'FED_DATASTORE', 1, N'FED-PEP-2026-CR001', NULL);
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KORENET-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = NULL OR ([regulatory_reference] IS NULL AND NULL IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [sanctions_program])
VALUES (NEWID(), N'KORENET-001', N'SANCTIONS_HOLD', N'OFAC payment system operator screening - SDN list review', '2026-02-06T22:37:00Z', N'OFAC_SDN_LIST', 1, N'SDN');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'4ONE7-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = NULL OR ([regulatory_reference] IS NULL AND NULL IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [sanctions_program])
VALUES (NEWID(), N'4ONE7-001', N'SANCTIONS_HOLD', N'OFAC corporate screening - holding company SDN review', '2026-02-06T22:37:00Z', N'OFAC_SDN_LIST', 1, N'SDN');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'BFJ-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = NULL OR ([regulatory_reference] IS NULL AND NULL IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [sanctions_program])
VALUES (NEWID(), N'BFJ-001', N'SANCTIONS_HOLD', N'OFAC corporate screening - consulting services SDN review', '2026-02-06T22:37:00Z', N'OFAC_SDN_LIST', 1, N'SDN');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'AM-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = NULL OR ([regulatory_reference] IS NULL AND NULL IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [sanctions_program])
VALUES (NEWID(), N'AM-001', N'SANCTIONS_HOLD', N'OFAC individual screening - cross-border transaction review', '2026-02-06T22:37:00Z', N'OFAC_SDN_LIST', 1, N'SDN');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'EN-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = NULL OR ([regulatory_reference] IS NULL AND NULL IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [sanctions_program])
VALUES (NEWID(), N'EN-001', N'SANCTIONS_HOLD', N'OFAC PEP screening - Central Bank Official', '2026-02-06T22:37:00Z', N'OFAC_SDN_LIST', 1, N'SDN');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'LK-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = NULL OR ([regulatory_reference] IS NULL AND NULL IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [sanctions_program])
VALUES (NEWID(), N'LK-001', N'SANCTIONS_HOLD', N'OFAC PEP screening - Governor', '2026-02-06T22:37:00Z', N'OFAC_SDN_LIST', 1, N'SDN');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'FVH-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = NULL OR ([regulatory_reference] IS NULL AND NULL IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [sanctions_program])
VALUES (NEWID(), N'FVH-001', N'SANCTIONS_HOLD', N'OFAC screening - cross-border transaction pattern review', '2026-02-06T22:37:00Z', N'OFAC_SDN_LIST', 1, N'SDN');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'TMM-001' AND [restriction_type] = N'SANCTIONS_HOLD'
      AND ([regulatory_reference] = NULL OR ([regulatory_reference] IS NULL AND NULL IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [sanctions_program])
VALUES (NEWID(), N'TMM-001', N'SANCTIONS_HOLD', N'OFAC screening - cross-border transaction pattern review', '2026-02-06T22:37:00Z', N'OFAC_SDN_LIST', 1, N'SDN');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KC-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'WF-REG-2026-KC001' OR ([regulatory_reference] IS NULL AND N'WF-REG-2026-KC001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'KC-001', N'REGULATORY_HOLD', N'Corporate banking review - high-value cross-border USD transfers', '2026-02-06T22:37:00Z', N'WELLS_FARGO_DATASTORE', 1, N'WF-REG-2026-KC001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KORENET-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'WF-REG-2026-KORENET001' OR ([regulatory_reference] IS NULL AND N'WF-REG-2026-KORENET001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'KORENET-001', N'REGULATORY_HOLD', N'Payment system operator review - ACH/wire clearing access', '2026-02-06T22:37:00Z', N'WELLS_FARGO_DATASTORE', 1, N'WF-REG-2026-KORENET001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'BWM-001' AND [restriction_type] = N'SOFT_LOCK'
      AND ([regulatory_reference] = N'WF-CBT-2026-BWM001' OR ([regulatory_reference] IS NULL AND N'WF-CBT-2026-BWM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'BWM-001', N'SOFT_LOCK', N'Cross-border transfer pattern analysis - high-value wire review', '2026-02-06T22:37:00Z', N'WELLS_FARGO_DATASTORE', 1, N'WF-CBT-2026-BWM001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KC-001' AND [restriction_type] = N'COMPLIANCE_HOLD'
      AND ([regulatory_reference] = N'CITI-COMP-2026-KC001' OR ([regulatory_reference] IS NULL AND N'CITI-COMP-2026-KC001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'KC-001', N'COMPLIANCE_HOLD', N'Trust accounting compliance review - correspondent banking', '2026-02-06T22:37:00Z', N'CITI_DATASTORE', 1, N'CITI-COMP-2026-KC001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KORENET-001' AND [restriction_type] = N'COMPLIANCE_HOLD'
      AND ([regulatory_reference] = N'CITI-COMP-2026-KORENET001' OR ([regulatory_reference] IS NULL AND N'CITI-COMP-2026-KORENET001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'KORENET-001', N'COMPLIANCE_HOLD', N'Payment system operator compliance review - provisional credit review', '2026-02-06T22:37:00Z', N'CITI_DATASTORE', 1, N'CITI-COMP-2026-KORENET001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'BWM-001' AND [restriction_type] = N'TREASURY_RESTRICTION'
      AND ([regulatory_reference] = N'CITI-TREAS-2026-BWM001' OR ([regulatory_reference] IS NULL AND N'CITI-TREAS-2026-BWM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'BWM-001', N'TREASURY_RESTRICTION', N'Treasury operations review - high-value USD transfers flagged', '2026-02-06T22:37:00Z', N'CITI_DATASTORE', 1, N'CITI-TREAS-2026-BWM001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KORECHAIN-001' AND [restriction_type] = N'COMPLIANCE_HOLD'
      AND ([regulatory_reference] = N'CITI-COMP-2026-KORECHAIN001' OR ([regulatory_reference] IS NULL AND N'CITI-COMP-2026-KORECHAIN001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'KORECHAIN-001', N'COMPLIANCE_HOLD', N'Digital asset custody compliance review - OCC guidance', '2026-02-06T22:37:00Z', N'CITI_DATASTORE', 1, N'CITI-COMP-2026-KORECHAIN001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'AM-001' AND [restriction_type] = N'SOFT_LOCK'
      AND ([regulatory_reference] = N'CITI-CBT-2026-AM001' OR ([regulatory_reference] IS NULL AND N'CITI-CBT-2026-AM001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'AM-001', N'SOFT_LOCK', N'Cross-border transaction review - USD clearing pattern analysis', '2026-02-06T22:37:00Z', N'CITI_DATASTORE', 1, N'CITI-CBT-2026-AM001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KORENET-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'OCC-SUP-2026-KORENET001' OR ([regulatory_reference] IS NULL AND N'OCC-SUP-2026-KORENET001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'KORENET-001', N'REGULATORY_HOLD', N'OCC national bank supervision review - payment system access', '2026-02-06T22:37:00Z', N'OCC_DATASTORE', 1, N'OCC-SUP-2026-KORENET001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KC-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'OCC-SUP-2026-KC001' OR ([regulatory_reference] IS NULL AND N'OCC-SUP-2026-KC001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'KC-001', N'REGULATORY_HOLD', N'OCC corporate banking supervision - correspondent banking review', '2026-02-06T22:37:00Z', N'OCC_DATASTORE', 1, N'OCC-SUP-2026-KC001');
IF NOT EXISTS (SELECT 1 FROM [fabric].[regulatory_restrictions]
    WHERE [entity_id] = N'KORECHAIN-001' AND [restriction_type] = N'REGULATORY_HOLD'
      AND ([regulatory_reference] = N'OCC-DIG-2026-KORECHAIN001' OR ([regulatory_reference] IS NULL AND N'OCC-DIG-2026-KORECHAIN001' IS NULL)))
INSERT INTO [fabric].[regulatory_restrictions] ([restriction_id], [entity_id], [restriction_type], [reason], [created_at], [source], [is_active], [regulatory_reference])
VALUES (NEWID(), N'KORECHAIN-001', N'REGULATORY_HOLD', N'OCC digital asset custody supervision - interpretive letter review', '2026-02-06T22:37:00Z', N'OCC_DATASTORE', 1, N'OCC-DIG-2026-KORECHAIN001');

-- ============ Section B: conditional backfills (no-op on data-copy cutover) ============

-- RestoreVaultArrayNotNull: pg text[] -> nvarchar(max) JSON. Baseline already
-- creates these NOT NULL DEFAULT '[]'; this guard covers copied rows with NULL.
UPDATE [fabric].[Vaults] SET [AuthorizedSigners] = '[]' WHERE [AuthorizedSigners] IS NULL;
UPDATE [fabric].[Vaults] SET [PairedWallets]     = '[]' WHERE [PairedWallets]     IS NULL;
UPDATE [fabric].[Vaults] SET [IssuedCards]       = '[]' WHERE [IssuedCards]       IS NULL;
UPDATE [fabric].[Vaults] SET [IntegrationTags]   = '[]' WHERE [IntegrationTags]   IS NULL;

-- BackfillSettlementVaultIds: link settlement_transactions to vaults.
UPDATE st
SET    vault_id = customer_id, reconciled_at = SYSUTCDATETIME()
FROM   [fabric].[settlement_transactions] st
WHERE  vault_id IS NULL
  AND  customer_id IS NOT NULL
  AND  customer_id IN (SELECT [Id] FROM [fabric].[Vaults]);

-- VaultReservationV2 data ops (DDL is superseded by the SqlServerBaseline):
-- canonicalize legacy status strings and backfill IdempotencyKey.
UPDATE [fabric].[TreasuryReservations] SET [Status] =
    CASE
        WHEN LOWER([Status]) IN ('reserved','pending')     THEN 'RESERVED'
        WHEN LOWER([Status]) IN ('committed','completed')  THEN 'COMMITTED'
        WHEN LOWER([Status]) IN ('rolled_back','released') THEN 'RELEASED'
        ELSE 'EXPIRED'
    END
WHERE [Status] NOT IN ('RESERVED','COMMITTED','RELEASED','EXPIRED');

UPDATE [fabric].[TreasuryReservations] SET [IdempotencyKey] = [ReservationId]
WHERE [IdempotencyKey] = '';

-- VaultBalances seeded from Vaults on first prepare (runtime also self-seeds;
-- this retains the migration's first-prepare convenience).
INSERT INTO [fabric].[VaultBalances] ([VaultId], [Currency], [AvailableBalance], [ReservedBalance], [UpdatedAt])
SELECT v.[Id], v.[Currency], v.[Balance], 0, SYSUTCDATETIME()
FROM   [fabric].[Vaults] v
WHERE  NOT EXISTS (SELECT 1 FROM [fabric].[VaultBalances] vb WHERE vb.[VaultId] = v.[Id]);

PRINT '041_fabricdata_dataops_port complete';
GO