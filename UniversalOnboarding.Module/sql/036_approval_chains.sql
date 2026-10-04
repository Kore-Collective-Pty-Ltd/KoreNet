-- =====================================================================
-- Fragment 036 — Approval chain definitions (§33)
-- Universal Onboarding Factory — MSSQL / Azure SQL ONLY.
--
-- policy.approval_chains is the reusable POLICY describing HOW a subject is
-- approved: an ordered stage list plus the evaluation mode
-- (serial | parallel | threshold | quorum | delegated) and, for delegated
-- chains, the authority-delegation windows. Decisions themselves stay on
-- onboarding.approvals (scoped per chain via subject_ref = chain_key) —
-- this table is the definition, not the ledger.
--
-- Mirrors Entities/ApprovalChainEntities.cs (ApprovalChainDefinitionEntity +
-- ApprovalChainDefinitionConfiguration): unique chain_key, (subject, active)
-- index, CHECK constraints on mode and quorum_pct.
-- =====================================================================
SET NOCOUNT ON;
GO

-- Schema is created by 001_universal_onboarding_mssql.sql; guard for
-- standalone fragment execution.
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'policy')
    EXEC('CREATE SCHEMA policy AUTHORIZATION dbo');
GO

-- ---------- policy.approval_chains ----------
IF OBJECT_ID('policy.approval_chains', 'U') IS NULL
BEGIN
    CREATE TABLE policy.approval_chains (
        chain_id                uniqueidentifier NOT NULL CONSTRAINT PK_approval_chains PRIMARY KEY DEFAULT NEWID(),
        chain_key               nvarchar(128)  NOT NULL,   -- bank | sovereign | vendor | ... (lowercase)
        subject                 nvarchar(32)   NOT NULL CONSTRAINT DF_ac_subject DEFAULT 'submission',
        mode                    nvarchar(16)   NOT NULL CONSTRAINT DF_ac_mode DEFAULT 'serial',
        stages_json             nvarchar(max)  NOT NULL CONSTRAINT DF_ac_stages DEFAULT '[]',
        threshold_count         int            NULL,       -- approved-stage count for mode=threshold; NULL → all required
        quorum_pct              int            NULL,       -- 1–100, ceil applied, for mode=quorum
        delegation_rules_json   nvarchar(max)  NOT NULL CONSTRAINT DF_ac_delegation DEFAULT '[]',
        applies_to_kinds_json   nvarchar(max)  NOT NULL CONSTRAINT DF_ac_kinds DEFAULT '[]',
        active                  bit            NOT NULL CONSTRAINT DF_ac_active DEFAULT 1,
        created_at              datetime2      NOT NULL CONSTRAINT DF_ac_created DEFAULT SYSUTCDATETIME(),
        row_version             rowversion     NOT NULL,
        CONSTRAINT UQ_approval_chains_key UNIQUE (chain_key),
        -- Fail closed at the database boundary too.
        CONSTRAINT CK_approval_chains_mode CHECK (mode IN ('serial','parallel','threshold','quorum','delegated')),
        CONSTRAINT CK_approval_chains_quorum CHECK (quorum_pct IS NULL OR (quorum_pct BETWEEN 1 AND 100))
    );
    CREATE INDEX IX_approval_chains_subject_active
        ON policy.approval_chains (subject, active);
END
GO
