-- omega777-execution-controls.sql
-- Durable stores for the Omega777 outbound execution controls:
--   omega777.instructions          -> SqlInstructionJournal (OmegaEternal)
--   omega777.mandate_usage         -> SqlMandateUsageLedger (OmegaSovereign cumulative limits)
--   omega777.mandate_reservations  -> SqlMandateUsageLedger
--   omega777.release_decisions     -> SqlReleaseDecisionStore (OmegaSupreme)
--   omega777.route_activations     -> SqlRouteRegistry (OmegaSupreme / OmegaAssurance)
--   omega777.route_findings        -> SqlRouteFindingStore (OmegaAssurance)
-- Idempotent: safe to run repeatedly. Creates tables only; inserts no data,
-- infers no mandate and records no bank confirmation for existing payments.
-- Filtered indexes require these session options (sqlcmd defaults QUOTED_IDENTIFIER OFF).

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'omega777')
    EXEC('CREATE SCHEMA omega777');
GO

IF OBJECT_ID('omega777.instructions', 'U') IS NULL
BEGIN
    -- One row per outbound instruction (TRN). version is the compare-and-swap
    -- token; entry_json holds the full journal entry including the original
    -- instruction so recovery re-presents exactly what was authorised.
    CREATE TABLE omega777.instructions
    (
        instruction_id NVARCHAR(128)  NOT NULL CONSTRAINT PK_omega777_instructions PRIMARY KEY,
        state          NVARCHAR(32)   NOT NULL,
        version        BIGINT         NOT NULL,
        bank_reference NVARCHAR(128)  NULL,
        ull_record_id  NVARCHAR(128)  NULL,
        entry_json     NVARCHAR(MAX)  NOT NULL,
        created_at     DATETIMEOFFSET NOT NULL,
        updated_at     DATETIMEOFFSET NOT NULL
    );
END
GO

IF OBJECT_ID('omega777.mandate_usage', 'U') IS NULL
BEGIN
    CREATE TABLE omega777.mandate_usage
    (
        mandate_id NVARCHAR(128)   NOT NULL CONSTRAINT PK_omega777_mandate_usage PRIMARY KEY,
        used       DECIMAL(38, 18) NOT NULL CONSTRAINT CK_omega777_mandate_usage_used CHECK (used >= 0)
    );
END
GO

IF OBJECT_ID('omega777.mandate_reservations', 'U') IS NULL
BEGIN
    CREATE TABLE omega777.mandate_reservations
    (
        mandate_id     NVARCHAR(128)   NOT NULL,
        instruction_id NVARCHAR(128)   NOT NULL,
        amount         DECIMAL(38, 18) NOT NULL CONSTRAINT CK_omega777_reservation_amount CHECK (amount > 0),
        reserved_at    DATETIMEOFFSET  NOT NULL,
        CONSTRAINT PK_omega777_mandate_reservations PRIMARY KEY (mandate_id, instruction_id)
    );
END
GO

IF OBJECT_ID('omega777.release_decisions', 'U') IS NULL
BEGIN
    -- Signed scoped GO/NO-GO decisions (OmegaSupreme). Insert-only; canonical_payload
    -- is the signed commitment so a conflicting re-save is detected.
    CREATE TABLE omega777.release_decisions
    (
        decision_id       NVARCHAR(128)  NOT NULL CONSTRAINT PK_omega777_release_decisions PRIMARY KEY,
        canonical_payload NVARCHAR(MAX)  NOT NULL,
        decision_json     NVARCHAR(MAX)  NOT NULL,
        recorded_at       DATETIMEOFFSET NOT NULL
    );
END
GO

IF OBJECT_ID('omega777.route_activations', 'U') IS NULL
BEGIN
    -- Current activation state per route, shared by every replica (OmegaSupreme / OmegaAssurance).
    CREATE TABLE omega777.route_activations
    (
        route_id        NVARCHAR(128)  NOT NULL CONSTRAINT PK_omega777_route_activations PRIMARY KEY,
        state           NVARCHAR(32)   NOT NULL,
        activation_json NVARCHAR(MAX)  NOT NULL,
        changed_at      DATETIMEOFFSET NOT NULL
    );
END
GO

IF OBJECT_ID('omega777.route_findings', 'U') IS NULL
BEGIN
    -- OmegaAssurance findings. Cleared by fresh evidence, never deleted.
    CREATE TABLE omega777.route_findings
    (
        finding_id       NVARCHAR(256)  NOT NULL CONSTRAINT PK_omega777_route_findings PRIMARY KEY,
        route_id         NVARCHAR(128)  NOT NULL,
        failed_condition NVARCHAR(64)   NOT NULL,
        observed_at      DATETIMEOFFSET NOT NULL,
        evidence_ref     NVARCHAR(512)  NOT NULL,
        cleared_at       DATETIMEOFFSET NULL,
        finding_json     NVARCHAR(MAX)  NOT NULL
    );
END
GO

-- Indexes are created independently of their tables so a re-run repairs a partial apply.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_omega777_instructions_state' AND object_id = OBJECT_ID('omega777.instructions'))
    CREATE INDEX IX_omega777_instructions_state ON omega777.instructions (state, created_at);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_omega777_instructions_bank_ref' AND object_id = OBJECT_ID('omega777.instructions'))
    CREATE INDEX IX_omega777_instructions_bank_ref ON omega777.instructions (bank_reference) WHERE bank_reference IS NOT NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_omega777_route_findings_open' AND object_id = OBJECT_ID('omega777.route_findings'))
    CREATE INDEX IX_omega777_route_findings_open ON omega777.route_findings (route_id, observed_at) WHERE cleared_at IS NULL;
GO
