-- Incident #9589: additive SQL Server migration; deploy through governed DB workflow.
-- Receipt means recipient acknowledgement only, never mission completion.
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'fabric') IS NULL
    THROW 51000, 'Required Fabric schema is not provisioned', 1;
IF OBJECT_ID(N'fabric.agent_mail_delivery_receipts', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.agent_mail_delivery_receipts (
        ReceiptId binary(32) NOT NULL,
        PrincipalHash binary(32) NOT NULL,
        MessageHash binary(32) NOT NULL,
        Recipient nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
        CorrelationId nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        AcknowledgedAtUtc datetime2(7) NOT NULL
            CONSTRAINT DF_agent_mail_receipt_time DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_agent_mail_delivery_receipts PRIMARY KEY (ReceiptId),
        CONSTRAINT UQ_agent_mail_delivery_identity UNIQUE
            (PrincipalHash, MessageHash, Recipient, CorrelationId)
    );
END;
COMMIT TRANSACTION;
-- Runtime role grants and schema verification are separate governed steps.
-- Do not grant UPDATE or DELETE to the acknowledgement writer.
