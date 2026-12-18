IF OBJECT_ID(N'dbo.ledger_entries', 'U') IS NULL
CREATE TABLE dbo.ledger_entries (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    settlement_id NVARCHAR(140) NOT NULL,
    execution_id NVARCHAR(140) NOT NULL,

    account_from NVARCHAR(140) NOT NULL,
    account_to NVARCHAR(140) NOT NULL,
    currency CHAR(3) NOT NULL,
    amount NUMERIC(30,8) NOT NULL,
    equivalent_amount NUMERIC(30,18),
    debit BIT NOT NULL,
    transaction_type NVARCHAR(50) NOT NULL,
    reference NVARCHAR(200) NOT NULL,

    approval_required BIT DEFAULT 0,
    approval_received BIT DEFAULT 0,
    approver_address NVARCHAR(200),
    compliance_status NVARCHAR(50) NOT NULL,

    audit_keccak NVARCHAR(140) UNIQUE NOT NULL,
    audit_sha256 NVARCHAR(64),
    initiator_signature NVARCHAR(400) NOT NULL,
    approver_signature NVARCHAR(400),
    anchor_tx NVARCHAR(200),
    settlement_tx NVARCHAR(200),

    status NVARCHAR(20) NOT NULL,
    clearing_timestamp DATETIMEOFFSET,
    settlement_timestamp DATETIMEOFFSET,
    value_date DATE NOT NULL,

    created_at DATETIMEOFFSET DEFAULT SYSDATETIMEOFFSET(),
    updated_at DATETIMEOFFSET DEFAULT SYSDATETIMEOFFSET(),
    created_by NVARCHAR(200) NOT NULL,

    CONSTRAINT valid_amount CHECK (amount > 0),
    CONSTRAINT valid_status CHECK (status IN ('PENDING', 'CLEARED', 'SETTLED', 'FAILED', 'REVERSED'))
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ledger_settlement_id' AND object_id = OBJECT_ID(N'dbo.ledger_entries'))
CREATE INDEX idx_ledger_settlement_id ON dbo.ledger_entries(settlement_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ledger_audit_keccak' AND object_id = OBJECT_ID(N'dbo.ledger_entries'))
CREATE INDEX idx_ledger_audit_keccak ON dbo.ledger_entries(audit_keccak);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ledger_status' AND object_id = OBJECT_ID(N'dbo.ledger_entries'))
CREATE INDEX idx_ledger_status ON dbo.ledger_entries(status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ledger_value_date' AND object_id = OBJECT_ID(N'dbo.ledger_entries'))
CREATE INDEX idx_ledger_value_date ON dbo.ledger_entries(value_date);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ledger_created_at' AND object_id = OBJECT_ID(N'dbo.ledger_entries'))
CREATE INDEX idx_ledger_created_at ON dbo.ledger_entries(created_at);

IF OBJECT_ID(N'dbo.settlement_audit_trail', 'U') IS NULL
CREATE TABLE dbo.settlement_audit_trail (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    settlement_id NVARCHAR(140) NOT NULL,
    audit_keccak NVARCHAR(140) NOT NULL,
    action NVARCHAR(50) NOT NULL,
    actor_address NVARCHAR(200) NOT NULL,
    transaction_hash NVARCHAR(200),
    [timestamp] DATETIMEOFFSET DEFAULT SYSDATETIMEOFFSET(),
    metadata NVARCHAR(MAX) CHECK (metadata IS NULL OR ISJSON(metadata) = 1),

    FOREIGN KEY (audit_keccak) REFERENCES dbo.ledger_entries(audit_keccak)
);

IF OBJECT_ID(N'dbo.compliance_oversight', 'U') IS NULL
CREATE TABLE dbo.compliance_oversight (
    id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    settlement_id NVARCHAR(140) NOT NULL,
    oversight_type NVARCHAR(50) NOT NULL,
    check_status NVARCHAR(50) NOT NULL,
    officer_id NVARCHAR(140) NOT NULL,
    check_timestamp DATETIMEOFFSET DEFAULT SYSDATETIMEOFFSET(),
    notes NVARCHAR(MAX),
    expiry_date DATETIMEOFFSET,

    FOREIGN KEY (settlement_id) REFERENCES dbo.ledger_entries(settlement_id)
);
GO

CREATE OR ALTER VIEW dbo.settlement_monitoring AS
SELECT
    le.settlement_id,
    le.execution_id,
    le.amount,
    le.currency,
    le.status,
    le.clearing_timestamp,
    le.settlement_timestamp,
    le.audit_keccak,
    le.anchor_tx,
    le.settlement_tx,
    le.approval_required,
    le.approval_received,
    COUNT(sat.id) AS audit_trail_entries
FROM dbo.ledger_entries le
LEFT JOIN dbo.settlement_audit_trail sat ON le.audit_keccak = sat.audit_keccak
GROUP BY
    le.settlement_id, le.execution_id, le.amount, le.currency,
    le.status, le.clearing_timestamp, le.settlement_timestamp,
    le.audit_keccak, le.anchor_tx, le.settlement_tx,
    le.approval_required, le.approval_received;
GO

CREATE OR ALTER TRIGGER dbo.update_ledger_entries_updated_at
    ON dbo.ledger_entries AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE le SET updated_at = SYSDATETIMEOFFSET()
    FROM dbo.ledger_entries le
    JOIN inserted i ON le.id = i.id
    JOIN deleted d ON i.id = d.id
    WHERE i.updated_at = d.updated_at;
END;
GO
