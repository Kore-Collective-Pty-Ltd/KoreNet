"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.ledgerFreezeCatalogSql = exports.LEDGER_FREEZE_CATALOG_VERSION = void 0;
exports.fingerprintLedgerFreezeSchema = fingerprintLedgerFreezeSchema;
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const maximumRows = 2048;
exports.LEDGER_FREEZE_CATALOG_VERSION = 3;
const catalogRow = zod_1.z.object({ kind: zod_1.z.string().min(1), identity: zod_1.z.string().min(1), definition: zod_1.z.string() }).strict();
// Deterministic SQL Server catalog snapshot covering the same facets the
// PostgreSQL fingerprint captured: schemas, relations, columns, constraints,
// indexes, triggers, sequences, functions and permissions. JSON facets are
// emitted with FOR JSON so the hash input is stable across runs.
exports.ledgerFreezeCatalogSql = `
WITH target_relations AS (
  SELECT o.object_id, o.name AS object_name, s.name AS schema_name, o.type AS object_type,
         s.name + N'.' + o.name AS qualified_name
  FROM sys.objects o
  JOIN sys.schemas s ON s.schema_id = o.schema_id
  WHERE o.is_ms_shipped = 0
    AND ((s.name = @p1 AND o.type IN ('U','V','SN','SO','TR','FN','IF','TF'))
      OR (s.name = @p2 AND o.name IN (@p3, @p4)))
  UNION ALL
  SELECT sq.object_id, sq.name, s.name, 'SO',
         s.name + N'.' + sq.name
  FROM sys.sequences sq JOIN sys.schemas s ON s.schema_id = sq.schema_id
  WHERE s.name = @p1
), metadata AS (
  SELECT N'schema' AS kind, s.name AS identity,
    (SELECT s.name AS name, dp.name AS owner FOR JSON PATH, WITHOUT_ARRAY_WRAPPER) AS definition
  FROM sys.schemas s
  LEFT JOIN sys.database_principals dp ON dp.principal_id = s.principal_id
  WHERE s.name IN (@p1, @p2)
  UNION ALL
  SELECT N'permission', SCHEMA_NAME(o.schema_id) + N'.' + o.name + N':' + dp2.name + N':' + p.permission_name,
    (SELECT p.permission_name AS [permission], p.state_desc AS [state], dp2.name AS grantee
     FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
  FROM sys.database_permissions p
  JOIN sys.objects o ON o.object_id = p.major_id AND p.class = 1
  JOIN sys.database_principals dp2 ON dp2.principal_id = p.grantee_principal_id
  WHERE o.object_id IN (SELECT object_id FROM target_relations)
  UNION ALL
  SELECT N'relation', tr.qualified_name,
    (SELECT tr.object_type AS [type], tr.schema_name AS [schema], tr.object_name AS name
     FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
  FROM target_relations tr
  UNION ALL
  SELECT N'column', tr.qualified_name + N'.' + c.name,
    (SELECT c.column_id AS [position], TYPE_NAME(c.user_type_id) AS [type],
        c.max_length AS maxLength, c.precision AS [precision], c.scale AS scale,
        c.is_nullable AS nullable, c.is_identity AS [identity], c.is_computed AS computed,
        CONVERT(nvarchar(max), dc.definition) AS [default],
        CONVERT(nvarchar(max), cc.definition) AS computedDefinition
     FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
  FROM target_relations tr
  JOIN sys.columns c ON c.object_id = tr.object_id
  LEFT JOIN sys.default_constraints dc ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id
  LEFT JOIN sys.computed_columns cc ON cc.object_id = c.object_id AND cc.column_id = c.column_id
  WHERE tr.object_type NOT IN ('TR','FN','IF','TF','SN','SO')
  UNION ALL
  SELECT N'constraint', tr.qualified_name + N'.' + o.name,
    (SELECT o.type_desc AS [type], CONVERT(nvarchar(max), cc.definition) AS [checkDefinition],
        fk.delete_referential_action_desc AS [onDelete], fk.update_referential_action_desc AS [onUpdate],
        OBJECT_SCHEMA_NAME(fk.referenced_object_id) + N'.' + OBJECT_NAME(fk.referenced_object_id) AS [references],
        o.is_disabled AS disabled, o.is_not_trusted AS notTrusted
     FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
  FROM target_relations tr
  JOIN sys.objects o ON o.parent_object_id = tr.object_id
    AND o.type IN ('C','F','PK','UQ','D')
  LEFT JOIN sys.check_constraints cc ON cc.object_id = o.object_id
  LEFT JOIN sys.foreign_keys fk ON fk.object_id = o.object_id
  UNION ALL
  SELECT N'index', tr.qualified_name + N'.' + i.name,
    (SELECT i.type_desc AS [type], i.is_unique AS [unique], i.is_disabled AS disabled,
        i.is_hypothetical AS hypothetical,
        (SELECT c.name AS [key], ic.is_descending_key AS [descending], ic.is_included_column AS included
         FROM sys.index_columns ic JOIN sys.columns c
           ON c.object_id = ic.object_id AND c.column_id = ic.column_id
         WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id
         ORDER BY ic.key_ordinal, ic.index_column_id FOR JSON PATH) AS [columns],
        CONVERT(nvarchar(max), i.filter_definition) AS [predicate]
     FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
  FROM target_relations tr
  JOIN sys.indexes i ON i.object_id = tr.object_id AND i.index_id > 0
  UNION ALL
  SELECT N'trigger', SCHEMA_NAME(o.schema_id) + N'.' + o.name,
    (SELECT o.type_desc AS [type], CONVERT(nvarchar(max), sm.definition) AS definition,
        o.is_disabled AS disabled, OBJECT_SCHEMA_NAME(o.parent_object_id) + N'.' + OBJECT_NAME(o.parent_object_id) AS parent
     FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
  FROM sys.triggers o
  LEFT JOIN sys.sql_modules sm ON sm.object_id = o.object_id
  WHERE o.parent_class = 1 AND o.parent_object_id IN (SELECT object_id FROM target_relations WHERE object_type = 'U')
  UNION ALL
  SELECT N'module', tr.qualified_name,
    (SELECT o.type_desc AS [type], CONVERT(nvarchar(max), sm.definition) AS definition
     FROM sys.objects o LEFT JOIN sys.sql_modules sm ON sm.object_id = o.object_id
     WHERE o.object_id = tr.object_id
     FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
  FROM target_relations tr
  WHERE tr.object_type IN ('FN','IF','TF','TR','V')
  UNION ALL
  SELECT N'sequence', tr.qualified_name,
    (SELECT TYPE_NAME(sq.system_type_id) AS [type], CONVERT(nvarchar(64), sq.start_value) AS [start],
        CONVERT(nvarchar(64), sq.increment) AS increment, CONVERT(nvarchar(64), sq.minimum_value) AS [min],
        CONVERT(nvarchar(64), sq.maximum_value) AS [max], sq.is_cached AS cached, sq.is_cycling AS cycle
     FROM sys.sequences sq WHERE sq.object_id = tr.object_id
     FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
  FROM target_relations tr
  WHERE tr.object_type = 'SO'
)
SELECT TOP (@p5) kind, identity, definition FROM metadata
ORDER BY kind COLLATE Latin1_General_100_BIN2, identity COLLATE Latin1_General_100_BIN2`;
async function fingerprintLedgerFreezeSchema(client) {
    const result = await client.query(exports.ledgerFreezeCatalogSql, ['ledger_freeze', 'dbo', 'ShadowLedgerEntries', 'LedgerFrozenKoreIds', maximumRows + 1]);
    const rows = zod_1.z.array(catalogRow).max(maximumRows).parse(result.rows);
    const identities = new Set(rows.map(row => `${row.kind}:${row.identity}`));
    if (identities.size !== rows.length)
        throw new Error('Duplicate catalog identity');
    for (const table of ['dbo.ShadowLedgerEntries', 'dbo.LedgerFrozenKoreIds']) {
        if (!identities.has(`relation:${table}`))
            throw new Error('Required ledger relation missing from catalog');
    }
    rows.sort((left, right) => {
        const leftKey = `${left.kind}:${left.identity}`;
        const rightKey = `${right.kind}:${right.identity}`;
        return leftKey < rightKey ? -1 : leftKey > rightKey ? 1 : 0;
    });
    return (0, approvalEnvelope_1.hashApprovalParameters)({ version: exports.LEDGER_FREEZE_CATALOG_VERSION, scope: 'ledger-freeze-catalog', rows });
}
//# sourceMappingURL=ledgerFreezeSchemaFingerprint.js.map