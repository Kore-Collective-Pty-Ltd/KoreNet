IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'koreid')
    EXEC (N'CREATE SCHEMA koreid');

IF OBJECT_ID(N'koreid.entanglements', 'U') IS NULL
CREATE TABLE koreid.entanglements (
    tenant_id uniqueidentifier NOT NULL,
    pairing_id nvarchar(450) NOT NULL,
    record nvarchar(max) NOT NULL CHECK (ISJSON(record) = 1),
    PRIMARY KEY (tenant_id, pairing_id),
    CHECK (JSON_VALUE(record, '$.PairingId') = pairing_id),
    CHECK (COALESCE(LEN(JSON_VALUE(record, '$.KoreIdA')), 0) > 0),
    CHECK (COALESCE(LEN(JSON_VALUE(record, '$.KoreIdB')), 0) > 0),
    CHECK (JSON_VALUE(record, '$.KoreIdA') <> JSON_VALUE(record, '$.KoreIdB')),
    CHECK (COALESCE(LEN(JSON_VALUE(record, '$.Purpose')), 0) > 0),
    CHECK (JSON_VALUE(record, '$.Revoked') IN ('true', 'false')),
    CHECK (JSON_VALUE(record, '$.Revoked') = 'false' OR
        (COALESCE(LEN(JSON_VALUE(record, '$.RevokedReason')), 0) > 0
         AND JSON_VALUE(record, '$.RevokedAtUtc') IS NOT NULL))
);

IF OBJECT_ID(N'koreid.entanglement_audit', 'U') IS NULL
CREATE TABLE koreid.entanglement_audit (
    tenant_id uniqueidentifier NOT NULL,
    pairing_id nvarchar(450) NOT NULL,
    event_type nvarchar(200) NOT NULL,
    occurred_at_utc datetime2 NOT NULL,
    evidence nvarchar(max) NOT NULL CHECK (ISJSON(evidence) = 1),
    PRIMARY KEY (tenant_id, pairing_id, event_type),
    FOREIGN KEY (tenant_id, pairing_id) REFERENCES koreid.entanglements (tenant_id, pairing_id),
    CHECK (event_type IN ('KoreIdEntanglement.Created', 'KoreIdEntanglement.Revoked'))
);

IF COL_LENGTH(N'koreid.entanglements', N'kore_id_a') IS NULL
    ALTER TABLE koreid.entanglements
        ADD kore_id_a AS CAST(JSON_VALUE(record, '$.KoreIdA') AS nvarchar(450));

IF COL_LENGTH(N'koreid.entanglements', N'kore_id_b') IS NULL
    ALTER TABLE koreid.entanglements
        ADD kore_id_b AS CAST(JSON_VALUE(record, '$.KoreIdB') AS nvarchar(450));

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_koreid_entanglements_entity_a'
    AND object_id = OBJECT_ID(N'koreid.entanglements'))
CREATE INDEX ix_koreid_entanglements_entity_a
    ON koreid.entanglements (tenant_id, kore_id_a);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_koreid_entanglements_entity_b'
    AND object_id = OBJECT_ID(N'koreid.entanglements'))
CREATE INDEX ix_koreid_entanglements_entity_b
    ON koreid.entanglements (tenant_id, kore_id_b);
GO

CREATE OR ALTER TRIGGER koreid.koreid_entanglement_mutation_guard
    ON koreid.entanglements AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted) AND NOT EXISTS (SELECT 1 FROM inserted)
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, 'KoreID relationships cannot be deleted; revoke them', 1;
    END;
    IF EXISTS (
        SELECT 1 FROM deleted d
        WHERE NOT EXISTS (SELECT 1 FROM inserted i
            WHERE i.tenant_id = d.tenant_id AND i.pairing_id = d.pairing_id))
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50002, 'KoreID relationship identity and binding are immutable', 1;
    END;
    IF EXISTS (
        SELECT 1 FROM inserted i JOIN deleted d
            ON i.tenant_id = d.tenant_id AND i.pairing_id = d.pairing_id
        WHERE JSON_MODIFY(JSON_MODIFY(JSON_MODIFY(d.record, '$.Revoked', NULL),
                '$.RevokedAtUtc', NULL), '$.RevokedReason', NULL)
            <> JSON_MODIFY(JSON_MODIFY(JSON_MODIFY(i.record, '$.Revoked', NULL),
                '$.RevokedAtUtc', NULL), '$.RevokedReason', NULL))
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50003, 'KoreID relationship identity and binding are immutable', 1;
    END;
    IF EXISTS (
        SELECT 1 FROM inserted i JOIN deleted d
            ON i.tenant_id = d.tenant_id AND i.pairing_id = d.pairing_id
        WHERE JSON_VALUE(d.record, '$.Revoked') = 'true' AND i.record <> d.record)
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50004, 'KoreID revocation evidence is permanent', 1;
    END;
    IF EXISTS (
        SELECT 1 FROM inserted i JOIN deleted d
            ON i.tenant_id = d.tenant_id AND i.pairing_id = d.pairing_id
        WHERE i.record <> d.record AND JSON_VALUE(i.record, '$.Revoked') <> 'true')
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50005, 'Only KoreID relationship revocation is permitted', 1;
    END;
END;
GO

CREATE OR ALTER TRIGGER koreid.koreid_entanglement_audit_guard
    ON koreid.entanglement_audit AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    ROLLBACK TRANSACTION;
    THROW 50006, 'KoreID relationship audit records are append-only', 1;
END;
GO
