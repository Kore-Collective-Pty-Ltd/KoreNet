-- omega-truth-store.sql
-- Durable store for the OMEGA777 truth mesh (KoreNet.OmegaEngine/TruthMesh/SqlTruthStore.cs).
-- Append-only: one row per committed TruthObject version; PK enforces
-- idempotent re-submission of the same version.
-- Idempotent: safe to run repeatedly.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'omega_truth')
    EXEC('CREATE SCHEMA omega_truth');
GO

IF OBJECT_ID('omega_truth.objects', 'U') IS NULL
BEGIN
    CREATE TABLE omega_truth.objects
    (
        event_id       NVARCHAR(128)   NOT NULL,
        version        INT             NOT NULL,
        transaction_id NVARCHAR(128)   NOT NULL,
        commitment     NVARCHAR(64)    NOT NULL,
        object_json    NVARCHAR(MAX)   NOT NULL,
        recorded_at    DATETIMEOFFSET  NOT NULL,
        CONSTRAINT PK_omega_truth_objects PRIMARY KEY (event_id, version)
    );

    CREATE INDEX IX_omega_truth_objects_txn ON omega_truth.objects (transaction_id);
    CREATE INDEX IX_omega_truth_objects_recorded ON omega_truth.objects (recorded_at);
END
GO
