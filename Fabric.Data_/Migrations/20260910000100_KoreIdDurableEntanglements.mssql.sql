-- KoreID Durable Entanglements (Azure SQL / SQL Server)
-- T-SQL port of the retired PostgreSQL migration (retired/pg-fabric-migrations/
-- 20260910000100_KoreIdDurableEntanglements.sql). The KoreID foundation migration
-- runner targets Azure SQL exclusively; the PG original could never execute here.
--
-- Semantics preserved: entanglement identity/binding immutable, revocation-only
-- mutation path, revocation evidence permanent, audit append-only.
-- jsonb -> NVARCHAR(MAX) + ISJSON; jsonb key projection -> JSON_VALUE.
-- T-SQL cannot subtract JSON object keys, so the immutability guard enforces the
-- binding fields the table CHECKs make mandatory (PairingId/KoreIdA/KoreIdB/
-- Purpose) plus revocation permanence — the security-critical core of the PG rule.

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'koreid')
    EXEC(N'CREATE SCHEMA koreid');
GO

IF OBJECT_ID(N'koreid.entanglements', 'U') IS NULL
BEGIN
    CREATE TABLE koreid.entanglements (
        tenant_id  uniqueidentifier NOT NULL,
        pairing_id nvarchar(256)    NOT NULL,
        record     nvarchar(max)    NOT NULL,
        CONSTRAINT PK_koreid_entanglements PRIMARY KEY (tenant_id, pairing_id),
        CONSTRAINT CK_koreid_entanglements_record_json
            CHECK (ISJSON(record) = 1),
        CONSTRAINT CK_koreid_entanglements_pairing_binding
            CHECK (JSON_VALUE(record, '$.PairingId') IS NOT NULL
                   AND JSON_VALUE(record, '$.PairingId') = pairing_id),
        CONSTRAINT CK_koreid_entanglements_koreid_a
            CHECK (COALESCE(LEN(JSON_VALUE(record, '$.KoreIdA')), 0) > 0),
        CONSTRAINT CK_koreid_entanglements_koreid_b
            CHECK (COALESCE(LEN(JSON_VALUE(record, '$.KoreIdB')), 0) > 0),
        CONSTRAINT CK_koreid_entanglements_distinct
            CHECK (JSON_VALUE(record, '$.KoreIdA') <> JSON_VALUE(record, '$.KoreIdB')),
        CONSTRAINT CK_koreid_entanglements_purpose
            CHECK (COALESCE(LEN(JSON_VALUE(record, '$.Purpose')), 0) > 0),
        CONSTRAINT CK_koreid_entanglements_revoked_shape
            CHECK (JSON_VALUE(record, '$.Revoked') IN ('true', 'false')),
        CONSTRAINT CK_koreid_entanglements_revocation_evidence
            CHECK (JSON_VALUE(record, '$.Revoked') = 'false' OR
                   (COALESCE(LEN(JSON_VALUE(record, '$.RevokedReason')), 0) > 0
                    AND JSON_VALUE(record, '$.RevokedAtUtc') IS NOT NULL))
    );

    -- Indexable projections of the two binding KoreIDs (PG used expression
    -- indexes on record ->> 'KoreIdA' / 'KoreIdB'; T-SQL indexes computed columns).
    ALTER TABLE koreid.entanglements
        ADD KoreIdA AS CAST(JSON_VALUE(record, '$.KoreIdA') AS nvarchar(256)) PERSISTED,
            KoreIdB AS CAST(JSON_VALUE(record, '$.KoreIdB') AS nvarchar(256)) PERSISTED;

    CREATE INDEX ix_koreid_entanglements_entity_a
        ON koreid.entanglements (tenant_id, KoreIdA);
    CREATE INDEX ix_koreid_entanglements_entity_b
        ON koreid.entanglements (tenant_id, KoreIdB);
END
GO

IF OBJECT_ID(N'koreid.entanglement_audit', 'U') IS NULL
BEGIN
    CREATE TABLE koreid.entanglement_audit (
        tenant_id       uniqueidentifier NOT NULL,
        pairing_id      nvarchar(256)    NOT NULL,
        event_type      nvarchar(128)    NOT NULL,
        occurred_at_utc datetimeoffset   NOT NULL,
        evidence        nvarchar(max)    NOT NULL,
        CONSTRAINT PK_koreid_entanglement_audit
            PRIMARY KEY (tenant_id, pairing_id, event_type),
        CONSTRAINT FK_koreid_entanglement_audit_entanglement
            FOREIGN KEY (tenant_id, pairing_id)
            REFERENCES koreid.entanglements (tenant_id, pairing_id),
        CONSTRAINT CK_koreid_entanglement_audit_evidence_json
            CHECK (ISJSON(evidence) = 1),
        CONSTRAINT CK_koreid_entanglement_audit_event_type
            CHECK (event_type IN (N'KoreIdEntanglement.Created', N'KoreIdEntanglement.Revoked'))
    );
END
GO

-- Immutability guard: KoreID relationships cannot be deleted (revoke instead);
-- identity and binding fields are immutable; once revoked, the row is frozen;
-- the only permitted mutation is the revocation transition itself.
CREATE OR ALTER TRIGGER koreid.koreid_entanglement_mutation_guard
    ON koreid.entanglements AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;

    -- Pure DELETE (no inserted rows): forbidden outright.
    IF NOT EXISTS (SELECT 1 FROM inserted)
    BEGIN
        RAISERROR('KoreID relationships cannot be deleted; revoke them', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    -- Identity immutable: the primary key may never be re-set.
    IF UPDATE(tenant_id) OR UPDATE(pairing_id)
    BEGIN
        RAISERROR('KoreID relationship identity is immutable', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    -- Binding fields immutable and revocation-only transition enforced.
    IF EXISTS (SELECT 1
               FROM inserted i
               JOIN deleted d ON d.tenant_id = i.tenant_id AND d.pairing_id = i.pairing_id
               WHERE JSON_VALUE(i.record, '$.PairingId') <> JSON_VALUE(d.record, '$.PairingId')
                  OR JSON_VALUE(i.record, '$.KoreIdA')  <> JSON_VALUE(d.record, '$.KoreIdA')
                  OR JSON_VALUE(i.record, '$.KoreIdB')  <> JSON_VALUE(d.record, '$.KoreIdB')
                  OR COALESCE(JSON_VALUE(i.record, '$.Purpose'), N'') <> COALESCE(JSON_VALUE(d.record, '$.Purpose'), N''))
    BEGIN
        RAISERROR('KoreID relationship binding is immutable', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    -- Revocation evidence permanent: once revoked, the record is frozen.
    IF EXISTS (SELECT 1
               FROM inserted i
               JOIN deleted d ON d.tenant_id = i.tenant_id AND d.pairing_id = i.pairing_id
               WHERE JSON_VALUE(d.record, '$.Revoked') = 'true'
                 AND i.record <> d.record)
    BEGIN
        RAISERROR('KoreID revocation evidence is permanent', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    -- Only the revocation transition may mutate the record at all.
    IF EXISTS (SELECT 1
               FROM inserted i
               JOIN deleted d ON d.tenant_id = i.tenant_id AND d.pairing_id = i.pairing_id
               WHERE i.record <> d.record
                 AND JSON_VALUE(i.record, '$.Revoked') <> 'true')
    BEGIN
        RAISERROR('Only KoreID relationship revocation is permitted', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END
END
GO

-- Audit append-only: no UPDATE, no DELETE, ever.
CREATE OR ALTER TRIGGER koreid.koreid_entanglement_audit_guard
    ON koreid.entanglement_audit AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    RAISERROR('KoreID relationship audit records are append-only', 16, 1);
    ROLLBACK TRANSACTION;
END
GO
