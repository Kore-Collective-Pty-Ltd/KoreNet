-- Ledger Truth Mesh discrepancy register (append-only evidence; no balances).
-- Idempotent versioned schema artifact — apply via the governed DB change path.
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'ledger') IS NULL EXEC(N'CREATE SCHEMA ledger');
IF OBJECT_ID(N'ledger.LedgerDiscrepancies', N'U') IS NULL
CREATE TABLE ledger.LedgerDiscrepancies (
    DiscrepancyId varchar(40) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
    Kind varchar(32) NOT NULL CHECK (Kind IN ('DUPLICATE','ORPHAN','MISSING_EVIDENCE','CONTRADICTION','REVERSAL','BREAK','REVIEW_REQUIRED')),
    Severity varchar(16) NOT NULL CHECK (Severity IN ('LOW','MEDIUM','HIGH','CRITICAL')),
    Subject nvarchar(256) NOT NULL,
    Source nvarchar(128) NOT NULL,
    [References] nvarchar(max) NOT NULL CHECK (ISJSON([References])=1),
    Detail nvarchar(2000) NOT NULL,
    RaisedAt datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'ledger.LedgerDiscrepancyResolutions', N'U') IS NULL
CREATE TABLE ledger.LedgerDiscrepancyResolutions (
    DiscrepancyId varchar(40) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY
        REFERENCES ledger.LedgerDiscrepancies (DiscrepancyId),
    Actor nvarchar(256) NOT NULL CHECK (LEN(Actor) > 0),
    Reason nvarchar(2000) NOT NULL CHECK (LEN(Reason) > 0),
    EvidenceReference nvarchar(512) NOT NULL CHECK (LEN(EvidenceReference) > 0),
    ResolvedAt datetimeoffset(7) NOT NULL,
    RecordedAt datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
COMMIT TRANSACTION;
