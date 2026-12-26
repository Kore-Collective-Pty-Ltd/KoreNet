"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.verifyExecutorSqlCutover = verifyExecutorSqlCutover;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const tables = [
    { name: 'runs', keys: ['tenant_id', 'correlation_id'], columns: ['tenant_id', 'correlation_id', 'runbook_id', 'idempotency_key_sha256', 'parameters_sha256', 'authority_id', 'acceptance_receipt', 'phase', 'result', 'result_sha256', 'created_at', 'recorded_at'] },
    { name: 'artifacts', keys: ['tenant_id', 'correlation_id', 'name'], columns: ['tenant_id', 'correlation_id', 'name', 'content_sha256', 'content', 'recorded_at'] },
    { name: 'operation_claims', keys: ['tenant_id', 'runbook_id', 'reference_sha256'], columns: ['tenant_id', 'correlation_id', 'runbook_id', 'reference_sha256', 'idempotency_id', 'payload_sha256', 'binding_sha256', 'recorded_at'] },
    { name: 'evidence_exports', keys: ['tenant_id', 'bundle_sha256'], columns: ['tenant_id', 'bundle_sha256', 'deployment_uid', 'export_correlation_id', 'exported_at', 'raw_bundle', 'imported_at'] },
    { name: 'historical_evidence', keys: ['tenant_id', 'bundle_sha256', 'pod_uid', 'source_path'], columns: ['tenant_id', 'bundle_sha256', 'deployment_uid', 'pod_uid', 'source_path', 'content_sha256', 'content'] },
];
const timestamps = new Set(['created_at', 'recorded_at', 'exported_at', 'imported_at']);
const identifiers = new Set(['tenant_id', 'correlation_id', 'deployment_uid', 'export_correlation_id', 'pod_uid', 'idempotency_id']);
const hash = (value) => (0, node_crypto_1.createHash)('sha256').update(value).digest('hex');
function canonical(value) {
    if (Array.isArray(value))
        return value.map(canonical);
    if (value !== null && typeof value === 'object') {
        return Object.fromEntries(Object.entries(value).sort(([first], [second]) => first.localeCompare(second))
            .map(([key, item]) => [key, canonical(item)]));
    }
    return value;
}
function normalize(column, value) {
    if (value === undefined)
        throw new Error('Cutover row has a missing column');
    if (value === null)
        return null;
    if (Buffer.isBuffer(value))
        return { binarySha256: hash(value), bytes: value.length };
    if (timestamps.has(column)) {
        const match = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,7}))?Z$/.exec(zod_1.z.string().parse(value));
        if (!match || (match[2]?.length === 7 && match[2][6] !== '0')) {
            throw new Error('Cutover timestamp is not a lossless UTC microsecond value');
        }
        return `${match[1]}.${(match[2] ?? '').slice(0, 6).padEnd(6, '0')}Z`;
    }
    if (identifiers.has(column))
        return zod_1.z.string().uuid().parse(value).toLowerCase();
    if (column === 'acceptance_receipt')
        return canonical(typeof value === 'string' ? JSON.parse(value) : value);
    return value;
}
function snapshot(rows, table, tenantId) {
    const result = new Map();
    for (const row of rows) {
        if (normalize('tenant_id', row['tenant_id']) !== tenantId.toLowerCase())
            throw new Error('Cutover tenant boundary mismatch');
        if (row['result'] !== undefined && row['result'] !== null &&
            (typeof row['result'] !== 'string' || hash(row['result']) !== row['result_sha256'])) {
            throw new Error('Cutover outcome integrity mismatch');
        }
        for (const [content, digest] of [['content', 'content_sha256'], ['raw_bundle', 'bundle_sha256']]) {
            if (table.columns.includes(content) &&
                (!Buffer.isBuffer(row[content]) || hash(row[content]) !== row[digest])) {
                throw new Error('Cutover evidence integrity mismatch');
            }
        }
        const key = JSON.stringify(table.keys.map(column => normalize(column, row[column])));
        if (result.has(key))
            throw new Error('Cutover duplicate source or target key');
        result.set(key, JSON.stringify(table.columns.map(column => normalize(column, row[column]))));
    }
    return result;
}
async function verifyExecutorSqlCutover(input) {
    zod_1.z.string().uuid().parse(input.tenantId);
    zod_1.z.string().uuid().parse(input.correlationId);
    zod_1.z.string().min(1).parse(input.sourceDatabase);
    zod_1.z.string().min(1).parse(input.targetDatabase);
    const sourceIdentity = await input.source('SELECT current_database() AS database, version FROM executor_persistence.schema_version WHERE singleton = true', input.tenantId);
    const targetIdentity = await input.target('SELECT DB_NAME() AS database, [version] AS version FROM executor_persistence.schema_version WHERE singleton = 1', input.tenantId);
    if (sourceIdentity.length !== 1 || sourceIdentity[0]['database'] !== input.sourceDatabase || sourceIdentity[0]['version'] !== 1
        || targetIdentity.length !== 1 || targetIdentity[0]['database'] !== input.targetDatabase || targetIdentity[0]['version'] !== 1) {
        throw new Error('Cutover database identity or schema version mismatch');
    }
    const reports = [];
    for (const table of tables) {
        const pgColumns = table.columns.map(column => timestamps.has(column)
            ? `to_char(${column} AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') AS ${column}` : column);
        const sqlColumns = table.columns.map(column => timestamps.has(column)
            ? `CONVERT(varchar(27), ${column}, 126) + 'Z' AS ${column}` : column);
        const source = snapshot(await input.source(`SELECT ${pgColumns.join(', ')} FROM executor_persistence.${table.name} WHERE tenant_id = $1`, input.tenantId), table, input.tenantId);
        const target = snapshot(await input.target(`SELECT ${sqlColumns.join(', ')} FROM executor_persistence.${table.name} WHERE tenant_id = @tenantId`, input.tenantId), table, input.tenantId);
        const equal = source.size === target.size && [...source].every(([key, value]) => target.get(key) === value);
        reports.push({ table: table.name, sourceRows: source.size, targetRows: target.size, matched: equal });
    }
    return {
        correlationId: input.correlationId, tenantId: input.tenantId,
        sourceDatabase: input.sourceDatabase, targetDatabase: input.targetDatabase,
        eventType: 'EXECUTOR_SQL_CUTOVER_RECONCILIATION', timestampUtc: new Date().toISOString(),
        verdict: reports.every(report => report.matched) ? 'PASS' : 'BLOCKED', tables: reports,
        authorityCutover: false,
    };
}
//# sourceMappingURL=executorSqlCutoverVerification.js.map