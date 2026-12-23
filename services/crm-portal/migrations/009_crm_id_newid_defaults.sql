-- 009_crm_id_newid_defaults.sql
-- Production defect repair: every reviewed crm.* table declares
--   id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID()
-- in 001_main_sqlserver.sql, and the reviewed application insert paths
-- deliberately omit id, relying on that database default. KoreNetProd drifted
-- from that contract: almost every crm.* id column has no default, so any
-- insert that omits id fails with SQL Server error 515 (cannot insert NULL
-- into column 'id') surfaced to the portal as an ODBC driver error. Confirmed
-- in production logs on POST /api/payroll -> INSERT INTO crm.crm_contacts
-- (CRM_6440) on 2026-12-20/21.
--
-- This migration is additive and idempotent. For each reviewed table it adds
-- DEFAULT (NEWID()) FOR [id] only when the id column is a plain
-- uniqueidentifier non-identity column and no default constraint exists. It
-- does not read, rewrite, delete, or re-key any row. A table that already has
-- an unreviewed (non-NEWID) default fails closed instead of being replaced.
-- Missing tables are skipped; the runbook post-check requires the full
-- reviewed set. The legacy crm.crm_pnr_go_live_state table is never
-- referenced, altered or dropped. Run only through
-- RB-CRM-SQL-SCHEMA-ALIGN-001.

SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    ---------------------------------------------------------------------
    -- crm.crm_accounts
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_accounts', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_accounts', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50100, N'crm.crm_accounts.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_accounts', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50101, N'crm.crm_accounts.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_accounts', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_accounts]
                ADD CONSTRAINT [DF_crm_accounts_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_bank_entities
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_bank_entities', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_bank_entities', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50102, N'crm.crm_bank_entities.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_bank_entities', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50103, N'crm.crm_bank_entities.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_bank_entities', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_bank_entities]
                ADD CONSTRAINT [DF_crm_bank_entities_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_banking_accounts
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_banking_accounts', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_banking_accounts', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50104, N'crm.crm_banking_accounts.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_banking_accounts', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50105, N'crm.crm_banking_accounts.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_banking_accounts', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_banking_accounts]
                ADD CONSTRAINT [DF_crm_banking_accounts_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_benefit_schemes
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_benefit_schemes', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_benefit_schemes', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50106, N'crm.crm_benefit_schemes.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_benefit_schemes', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50107, N'crm.crm_benefit_schemes.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_benefit_schemes', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_benefit_schemes]
                ADD CONSTRAINT [DF_crm_benefit_schemes_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_card_fund_settlements
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_card_fund_settlements', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_card_fund_settlements', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50108, N'crm.crm_card_fund_settlements.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_fund_settlements', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50109, N'crm.crm_card_fund_settlements.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_fund_settlements', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_card_fund_settlements]
                ADD CONSTRAINT [DF_crm_card_fund_settlements_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_card_loads
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_card_loads', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_card_loads', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50110, N'crm.crm_card_loads.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_loads', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50111, N'crm.crm_card_loads.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_loads', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_card_loads]
                ADD CONSTRAINT [DF_crm_card_loads_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_card_loads_archive_20260919
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_card_loads_archive_20260919', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_card_loads_archive_20260919', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50112, N'crm.crm_card_loads_archive_20260919.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_loads_archive_20260919', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50113, N'crm.crm_card_loads_archive_20260919.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_card_loads_archive_20260919', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_card_loads_archive_20260919]
                ADD CONSTRAINT [DF_crm_card_loads_archive_20260919_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_cards
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_cards', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_cards', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50114, N'crm.crm_cards.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_cards', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50115, N'crm.crm_cards.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_cards', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_cards]
                ADD CONSTRAINT [DF_crm_cards_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_case_events
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_case_events', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_case_events', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50116, N'crm.crm_case_events.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_case_events', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50117, N'crm.crm_case_events.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_case_events', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_case_events]
                ADD CONSTRAINT [DF_crm_case_events_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_cases
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_cases', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_cases', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50118, N'crm.crm_cases.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_cases', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50119, N'crm.crm_cases.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_cases', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_cases]
                ADD CONSTRAINT [DF_crm_cases_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_contacts
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_contacts', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_contacts', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50120, N'crm.crm_contacts.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_contacts', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50121, N'crm.crm_contacts.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_contacts', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_contacts]
                ADD CONSTRAINT [DF_crm_contacts_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_corridor_links
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_corridor_links', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_corridor_links', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50122, N'crm.crm_corridor_links.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_corridor_links', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50123, N'crm.crm_corridor_links.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_corridor_links', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_corridor_links]
                ADD CONSTRAINT [DF_crm_corridor_links_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_crypto_transactions
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_crypto_transactions', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_crypto_transactions', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50124, N'crm.crm_crypto_transactions.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_crypto_transactions', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50125, N'crm.crm_crypto_transactions.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_crypto_transactions', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_crypto_transactions]
                ADD CONSTRAINT [DF_crm_crypto_transactions_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_employee_benefits
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_employee_benefits', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_employee_benefits', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50126, N'crm.crm_employee_benefits.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_employee_benefits', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50127, N'crm.crm_employee_benefits.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_employee_benefits', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_employee_benefits]
                ADD CONSTRAINT [DF_crm_employee_benefits_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_enterprise_sovereign_ncd
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_enterprise_sovereign_ncd', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_enterprise_sovereign_ncd', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50128, N'crm.crm_enterprise_sovereign_ncd.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_enterprise_sovereign_ncd', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50129, N'crm.crm_enterprise_sovereign_ncd.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_enterprise_sovereign_ncd', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_enterprise_sovereign_ncd]
                ADD CONSTRAINT [DF_crm_enterprise_sovereign_ncd_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_essl_records
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_essl_records', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_essl_records', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50130, N'crm.crm_essl_records.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_essl_records', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50131, N'crm.crm_essl_records.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_essl_records', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_essl_records]
                ADD CONSTRAINT [DF_crm_essl_records_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_institution_branches
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_institution_branches', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_institution_branches', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50132, N'crm.crm_institution_branches.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_institution_branches', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50133, N'crm.crm_institution_branches.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_institution_branches', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_institution_branches]
                ADD CONSTRAINT [DF_crm_institution_branches_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_institutions
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_institutions', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_institutions', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50134, N'crm.crm_institutions.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_institutions', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50135, N'crm.crm_institutions.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_institutions', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_institutions]
                ADD CONSTRAINT [DF_crm_institutions_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_instruments
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_instruments', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_instruments', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50136, N'crm.crm_instruments.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_instruments', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50137, N'crm.crm_instruments.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_instruments', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_instruments]
                ADD CONSTRAINT [DF_crm_instruments_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_liquidity_positions
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_liquidity_positions', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_liquidity_positions', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50138, N'crm.crm_liquidity_positions.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_liquidity_positions', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50139, N'crm.crm_liquidity_positions.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_liquidity_positions', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_liquidity_positions]
                ADD CONSTRAINT [DF_crm_liquidity_positions_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_m365_sync_log
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_m365_sync_log', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_m365_sync_log', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50140, N'crm.crm_m365_sync_log.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_m365_sync_log', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50141, N'crm.crm_m365_sync_log.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_m365_sync_log', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_m365_sync_log]
                ADD CONSTRAINT [DF_crm_m365_sync_log_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_nostro_accounts
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_nostro_accounts', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_nostro_accounts', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50142, N'crm.crm_nostro_accounts.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_nostro_accounts', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50143, N'crm.crm_nostro_accounts.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_nostro_accounts', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_nostro_accounts]
                ADD CONSTRAINT [DF_crm_nostro_accounts_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_notes
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_notes', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_notes', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50144, N'crm.crm_notes.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_notes', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50145, N'crm.crm_notes.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_notes', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_notes]
                ADD CONSTRAINT [DF_crm_notes_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_overdrafts
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_overdrafts', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_overdrafts', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50146, N'crm.crm_overdrafts.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_overdrafts', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50147, N'crm.crm_overdrafts.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_overdrafts', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_overdrafts]
                ADD CONSTRAINT [DF_crm_overdrafts_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_payments
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_payments', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_payments', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50148, N'crm.crm_payments.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payments', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50149, N'crm.crm_payments.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payments', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_payments]
                ADD CONSTRAINT [DF_crm_payments_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_payroll_mt199_log
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_payroll_mt199_log', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_payroll_mt199_log', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50150, N'crm.crm_payroll_mt199_log.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payroll_mt199_log', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50151, N'crm.crm_payroll_mt199_log.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payroll_mt199_log', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_payroll_mt199_log]
                ADD CONSTRAINT [DF_crm_payroll_mt199_log_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_payroll_runs
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_payroll_runs', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_payroll_runs', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50152, N'crm.crm_payroll_runs.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payroll_runs', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50153, N'crm.crm_payroll_runs.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payroll_runs', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_payroll_runs]
                ADD CONSTRAINT [DF_crm_payroll_runs_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_payroll_settings
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_payroll_settings', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_payroll_settings', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50154, N'crm.crm_payroll_settings.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payroll_settings', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50155, N'crm.crm_payroll_settings.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_payroll_settings', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_payroll_settings]
                ADD CONSTRAINT [DF_crm_payroll_settings_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_pipeline_deals
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_pipeline_deals', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_pipeline_deals', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50156, N'crm.crm_pipeline_deals.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_pipeline_deals', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50157, N'crm.crm_pipeline_deals.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_pipeline_deals', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_pipeline_deals]
                ADD CONSTRAINT [DF_crm_pipeline_deals_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_pipeline_stages
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_pipeline_stages', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_pipeline_stages', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50158, N'crm.crm_pipeline_stages.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_pipeline_stages', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50159, N'crm.crm_pipeline_stages.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_pipeline_stages', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_pipeline_stages]
                ADD CONSTRAINT [DF_crm_pipeline_stages_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_rails
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_rails', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_rails', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50160, N'crm.crm_rails.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_rails', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50161, N'crm.crm_rails.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_rails', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_rails]
                ADD CONSTRAINT [DF_crm_rails_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_revenue_records
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_revenue_records', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_revenue_records', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50162, N'crm.crm_revenue_records.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_revenue_records', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50163, N'crm.crm_revenue_records.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_revenue_records', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_revenue_records]
                ADD CONSTRAINT [DF_crm_revenue_records_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_tags
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_tags', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_tags', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50164, N'crm.crm_tags.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_tags', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50165, N'crm.crm_tags.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_tags', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_tags]
                ADD CONSTRAINT [DF_crm_tags_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_toggles
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_toggles', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_toggles', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50166, N'crm.crm_toggles.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_toggles', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50167, N'crm.crm_toggles.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_toggles', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_toggles]
                ADD CONSTRAINT [DF_crm_toggles_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_topology_edges
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_topology_edges', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_topology_edges', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50168, N'crm.crm_topology_edges.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_topology_edges', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50169, N'crm.crm_topology_edges.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_topology_edges', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_topology_edges]
                ADD CONSTRAINT [DF_crm_topology_edges_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_topology_nodes
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_topology_nodes', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_topology_nodes', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50170, N'crm.crm_topology_nodes.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_topology_nodes', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50171, N'crm.crm_topology_nodes.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_topology_nodes', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_topology_nodes]
                ADD CONSTRAINT [DF_crm_topology_nodes_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_treasuries
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_treasuries', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_treasuries', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50172, N'crm.crm_treasuries.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_treasuries', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50173, N'crm.crm_treasuries.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_treasuries', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_treasuries]
                ADD CONSTRAINT [DF_crm_treasuries_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_vaults
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_vaults', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_vaults', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50174, N'crm.crm_vaults.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_vaults', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50175, N'crm.crm_vaults.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_vaults', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_vaults]
                ADD CONSTRAINT [DF_crm_vaults_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_vostro_accounts
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_vostro_accounts', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_vostro_accounts', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50176, N'crm.crm_vostro_accounts.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_vostro_accounts', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50177, N'crm.crm_vostro_accounts.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_vostro_accounts', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_vostro_accounts]
                ADD CONSTRAINT [DF_crm_vostro_accounts_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.crm_wallets
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.crm_wallets', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.crm_wallets', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50178, N'crm.crm_wallets.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_wallets', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50179, N'crm.crm_wallets.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.crm_wallets', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[crm_wallets]
                ADD CONSTRAINT [DF_crm_wallets_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.overdraft_audit_log
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.overdraft_audit_log', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.overdraft_audit_log', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50180, N'crm.overdraft_audit_log.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_audit_log', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50181, N'crm.overdraft_audit_log.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_audit_log', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[overdraft_audit_log]
                ADD CONSTRAINT [DF_crm_overdraft_audit_log_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.overdraft_courtesy_deposits
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.overdraft_courtesy_deposits', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.overdraft_courtesy_deposits', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50182, N'crm.overdraft_courtesy_deposits.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_courtesy_deposits', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50183, N'crm.overdraft_courtesy_deposits.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_courtesy_deposits', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[overdraft_courtesy_deposits]
                ADD CONSTRAINT [DF_crm_overdraft_courtesy_deposits_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.overdraft_drawdowns
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.overdraft_drawdowns', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.overdraft_drawdowns', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50184, N'crm.overdraft_drawdowns.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_drawdowns', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50185, N'crm.overdraft_drawdowns.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_drawdowns', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[overdraft_drawdowns]
                ADD CONSTRAINT [DF_crm_overdraft_drawdowns_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.overdraft_extensions
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.overdraft_extensions', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.overdraft_extensions', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50186, N'crm.overdraft_extensions.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_extensions', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50187, N'crm.overdraft_extensions.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_extensions', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[overdraft_extensions]
                ADD CONSTRAINT [DF_crm_overdraft_extensions_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.overdraft_facilities
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.overdraft_facilities', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.overdraft_facilities', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50188, N'crm.overdraft_facilities.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_facilities', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50189, N'crm.overdraft_facilities.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_facilities', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[overdraft_facilities]
                ADD CONSTRAINT [DF_crm_overdraft_facilities_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- crm.overdraft_releases
    ---------------------------------------------------------------------
    IF OBJECT_ID(N'crm.overdraft_releases', N'U') IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM sys.columns AS c
            JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
            WHERE c.object_id = OBJECT_ID(N'crm.overdraft_releases', N'U')
              AND c.name = N'id'
              AND ty.name = N'uniqueidentifier'
              AND c.is_identity = 0
        )
            THROW 50190, N'crm.overdraft_releases.id is not a plain uniqueidentifier column', 1;

        IF EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_releases', N'U')
              AND c.name = N'id'
              AND UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
        )
            THROW 50191, N'crm.overdraft_releases.id has an unreviewed default constraint', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.default_constraints AS dc
            JOIN sys.columns AS c
              ON c.object_id = dc.parent_object_id
             AND c.column_id = dc.parent_column_id
            WHERE dc.parent_object_id = OBJECT_ID(N'crm.overdraft_releases', N'U')
              AND c.name = N'id'
        )
            ALTER TABLE crm.[overdraft_releases]
                ADD CONSTRAINT [DF_crm_overdraft_releases_id]
                DEFAULT (NEWID()) FOR [id];
    END;

    ---------------------------------------------------------------------
    -- Invariant check: after this migration every crm.* table with a plain
    -- uniqueidentifier non-identity id column must carry a NEWID default,
    -- except the legacy crm.crm_pnr_go_live_state table which this runbook
    -- never touches. This also covers any reviewed table above that already
    -- had the default and any crm table not in the explicit list.
    ---------------------------------------------------------------------
    IF EXISTS (
        SELECT 1
        FROM sys.tables AS t
        JOIN sys.schemas AS s ON s.schema_id = t.schema_id
        JOIN sys.columns AS c
          ON c.object_id = t.object_id
         AND c.name = N'id'
        JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
        LEFT JOIN sys.default_constraints AS dc
          ON dc.parent_object_id = t.object_id
         AND dc.parent_column_id = c.column_id
        WHERE s.name = N'crm'
          AND ty.name = N'uniqueidentifier'
          AND c.is_identity = 0
          AND t.name <> N'crm_pnr_go_live_state'
          AND (
              dc.object_id IS NULL
              OR UPPER(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition, N' ', N''), CHAR(9), N''), N'(', N''), N')', N'')) <> N'NEWID'
          )
    )
        THROW 50192, N'crm uniqueidentifier id columns still lack a NEWID default', 1;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
