-- Omega777 final outbound execution boundary — durable stores.
-- Referenced by KoreNet.OmegaEngine Omega777:SqlConnectionFactory
-- (OMEGA777_SQL_STORES=true / Omega777:SqlStores=true).

IF OBJECT_ID('dbo.omega777_instruction_journal', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.omega777_instruction_journal
    (
        instruction_id      NVARCHAR(64)   NOT NULL PRIMARY KEY,
        route               NVARCHAR(128)  NOT NULL,
        uetr                NVARCHAR(64)   NOT NULL,
        correlation_id      NVARCHAR(128)  NULL,
        amount              DECIMAL(38,10) NULL,
        currency            NVARCHAR(8)    NULL,
        beneficiary_account NVARCHAR(128)  NULL,
        execution_path      INT            NOT NULL,
        state               NVARCHAR(32)   NOT NULL,
        bank_reference      NVARCHAR(128)  NULL,
        last_error          NVARCHAR(MAX)  NULL,
        caller_id           NVARCHAR(256)  NULL,
        attempt_count       INT            NOT NULL CONSTRAINT DF_omega777_ij_attempts DEFAULT 0,
        created_at          DATETIME2(7)   NOT NULL,
        updated_at          DATETIME2(7)   NOT NULL
    );

    CREATE UNIQUE INDEX UX_omega777_instruction_journal_route_uetr
        ON dbo.omega777_instruction_journal (route, uetr);

    CREATE INDEX IX_omega777_instruction_journal_state
        ON dbo.omega777_instruction_journal (state)
        WHERE state IN ('Dispatching', 'Unknown');
END
GO
