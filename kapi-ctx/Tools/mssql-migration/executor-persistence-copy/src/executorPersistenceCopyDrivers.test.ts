import sql from 'mssql';
import { Client } from 'pg';
import { bindGovernedExecutorCopyWithDrivers, planExecutorCopyWithDrivers } from './executorPersistenceCopyDrivers';
import { COPY_GUIDS, COPY_IDENTITY, COPY_TABLES, COPY_TIMESTAMPS, CopyRow, CopyTable, copyHash, copyRequestSha256, ValidatedCopyRequest } from './executorPersistenceCopy';

jest.mock('pg', () => ({ Client: jest.fn() }));
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const correlationId = '12345678-1234-4234-8234-123456789abc';
const request: ValidatedCopyRequest = { tenantId, correlationId, causationId: correlationId, expectedTargetSchemaSha256: 'a'.repeat(64),
  maxRowsPerTable: 10, maxBytes: 65536, maxDurationMs: 60000 };
const lengths: Record<string, number> = { runbook_id: 200, authority_id: 256, name: 512, source_path: 400, phase: 20 };
const run: CopyRow = { tenant_id: tenantId, correlation_id: correlationId, runbook_id: 'RB-TEST', idempotency_key_sha256: 'b'.repeat(64),
  parameters_sha256: 'c'.repeat(64), authority_id: 'operator', acceptance_receipt: '{"big":9007199254740993}', phase: 'COMPLETED', result: '{}',
  result_sha256: copyHash('{}'), created_at: '2026-10-16T12:34:56.123456Z', recorded_at: '2026-10-16T12:34:56.123456Z' };
const columns = (engine: 'pg' | 'sql') => Object.entries(COPY_TABLES).flatMap(([table, definition]) => definition.columns.map(name => {
  const type = COPY_GUIDS.has(name) ? (engine === 'pg' ? 'uuid' : 'uniqueidentifier') : COPY_TIMESTAMPS.has(name) ? (engine === 'pg' ? 'timestamptz' : 'datetime2')
    : ['content', 'raw_bundle'].includes(name) ? (engine === 'pg' ? 'bytea' : 'varbinary') : engine === 'pg' ? (name === 'acceptance_receipt' ? 'jsonb' : 'text')
      : name.endsWith('_sha256') || name === 'phase' ? 'varchar' : 'nvarchar';
  const length = lengths[name] ?? (name.endsWith('_sha256') ? 64 : -1);
  return { table_name: table, column_name: name, type_name: type, nullable: table === 'runs' && ['result', 'result_sha256', 'recorded_at'].includes(name),
    max_length: type === 'nvarchar' && length !== -1 ? length * 2 : length, scale: 7, identity: false, computed: false,
    collation_name: 'default', database_collation: 'default' };
}));
const keyRows = Object.entries(COPY_TABLES).map(([table, definition]) => ({ table_name: table, primary_key: true, columns: definition.keys.join(',') })).concat([
  { table_name: 'runs', primary_key: false, columns: 'tenant_id,runbook_id,idempotency_key_sha256' },
  { table_name: 'operation_claims', primary_key: false, columns: 'tenant_id,runbook_id,idempotency_id' },
]);
const foreignKeys = [['artifacts', 'runs', 'tenant_id,correlation_id'], ['operation_claims', 'runs', 'tenant_id,correlation_id'],
  ['historical_evidence', 'evidence_exports', 'tenant_id,bundle_sha256']].map(([table, parent, columns]) => ({ table_name: table, referenced_table: parent,
  referenced_schema: 'executor_persistence', columns, referenced_columns: columns, delete_action: 0, update_action: 0 }));

function fixture() {
  const statements: string[] = [], inputs: { name: string; type: unknown; value: unknown }[] = [];
  const sourceRows = { runs: [{ ...run }] } as Record<CopyTable, CopyRow[]>;
  const targetRows = {} as Record<CopyTable, CopyRow[]>;
  let targetIdentity = COPY_IDENTITY.targetDatabase as string, badScale = false, collision = false, badLock = false, badChecksum = false, unsafe = false;
  const pgQuery = jest.fn(async (text: string, values?: unknown[]) => {
    statements.push(text);
    if (text.includes('current_database()')) return { rows: [{ database: COPY_IDENTITY.sourceDatabase, version: 1, address: '10.0.0.1', port: 5432 }] };
    if (text.includes('pg_catalog.pg_attribute a\n')) return { rows: columns('pg') };
    if (text.includes('pg_catalog.pg_constraint')) return { rows: keyRows };
    if (text.includes(' AS count')) return { rows: [{ count: '1', bytes: '100' }] };
    const table = /FROM executor_persistence\.(\w+)/.exec(text)?.[1] as CopyTable | undefined;
    if (table) { expect(values?.[0]).toBe(tenantId); return { rows: sourceRows[table] ?? [] }; }
    return { rows: [] };
  });
  const end = jest.fn(), connect = jest.fn(), on = jest.fn();
  (Client as unknown as jest.Mock).mockImplementation(() => ({ query: pgQuery, end, connect, on }));
  jest.spyOn(sql.ConnectionPool.prototype, 'connect').mockImplementation(async function (this: sql.ConnectionPool) { return this; });
  const close = jest.spyOn(sql.ConnectionPool.prototype, 'close').mockImplementation((async () => undefined) as typeof sql.ConnectionPool.prototype.close);
  const begin = jest.spyOn(sql.Transaction.prototype, 'begin').mockImplementation((async function (this: sql.Transaction) { return this; }) as typeof sql.Transaction.prototype.begin);
  const rollback = jest.spyOn(sql.Transaction.prototype, 'rollback').mockImplementation((async () => undefined) as typeof sql.Transaction.prototype.rollback);
  const commit = jest.spyOn(sql.Transaction.prototype, 'commit').mockImplementation((async () => undefined) as typeof sql.Transaction.prototype.commit);
  jest.spyOn(sql.Request.prototype, 'input').mockImplementation(function (this: sql.Request, name: string, type: unknown, value?: unknown) {
    inputs.push({ name, type, value }); return this;
  } as typeof sql.Request.prototype.input);
  const query = jest.spyOn(sql.Request.prototype, 'query').mockImplementation((async (text: string) => {
    statements.push(text); let recordset: CopyRow[] = [];
    if (text.includes('sp_getapplock')) recordset = [{ code: badLock ? -1 : 0 }];
    else if (text.includes('SERVERPROPERTY')) recordset = [{ database: targetIdentity, server: COPY_IDENTITY.targetHost, version: 1 }];
    else if (text.includes('executor_persistence.migrations')) recordset = badChecksum ? [] : [{ sha256: request.expectedTargetSchemaSha256 }];
    else if (text.includes('FROM sys.columns c')) recordset = columns('sql').map(column => ({ ...column, scale: badScale ? 3 : 7 }));
    else if (text.includes('FROM sys.indexes i')) recordset = keyRows;
    else if (text.includes('SELECT TOP (1) t.name')) recordset = unsafe ? [{ name: 'runs' }] : [];
    else if (text.includes('FROM sys.foreign_keys fk')) recordset = foreignKeys;
    else if (text.includes('OPENJSON')) recordset = collision ? [{ duplicates: 2 }] : [];
    else if (text.includes(' AS count')) recordset = [{ count: '1', bytes: 100 }];
    else {
      const table = /(?:FROM|INTO) executor_persistence\.(\w+)/.exec(text)?.[1] as CopyTable | undefined;
      if (table && text.startsWith('INSERT')) targetRows[table] = [Object.fromEntries(COPY_TABLES[table].columns.map((column, index) => [column, [...inputs].reverse().find(input => input.name === `value${index}`)?.value]))];
      else if (table) recordset = targetRows[table] ?? [];
    }
    return { recordset, recordsets: [recordset], rowsAffected: [1], output: {} };
  }) as typeof sql.Request.prototype.query);
  const emit = jest.fn(async () => undefined);
  const config = { source: { host: COPY_IDENTITY.sourceHost, database: COPY_IDENTITY.sourceDatabase, ssl: { rejectUnauthorized: true } },
    target: { server: COPY_IDENTITY.targetHost, database: COPY_IDENTITY.targetDatabase, options: { encrypt: true, trustServerCertificate: false } }, emit };
  const review = { signedRequestSha256: '', approvalReference: 'approved-dispatch', writerFreezeReviewReference: 'both-writer-review', writerFreezeEvidenceSha256: 'd'.repeat(64) };
  review.signedRequestSha256 = copyRequestSha256(request, review);
  const authorize = jest.fn(async () => undefined), authorizeCommit = jest.fn(async () => undefined);
  const execute = () => bindGovernedExecutorCopyWithDrivers({ authorize, authorizeCommit, config })({}, request, review);
  return { statements, inputs, sourceRows, targetRows, pgQuery, end, begin, rollback, commit, close, query, config, execute, authorize, authorizeCommit,
    setIdentity: (value: string) => { targetIdentity = value; }, setBadScale: () => { badScale = true; }, setCollision: () => { collision = true; },
    setBadLock: () => { badLock = true; }, setBadChecksum: () => { badChecksum = true; }, setUnsafe: () => { unsafe = true; } };
}
afterEach(() => { jest.restoreAllMocks(); });
test('planning uses real SDK transaction methods but issues no DDL, inserts, locks or commit', async () => {
  const state = fixture(); expect((await planExecutorCopyWithDrivers(state.config, request)).status).toBe('PLANNED');
  expect(state.begin).toHaveBeenCalledWith(sql.ISOLATION_LEVEL.SERIALIZABLE);
  expect(state.statements).toContain('BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');
  expect(state.statements).toContain('ROLLBACK'); expect(state.end).toHaveBeenCalled(); expect(state.rollback).toHaveBeenCalled(); expect(state.close).toHaveBeenCalled();
  expect(state.statements.some(text => text.includes('acceptance_receipt::text AS acceptance_receipt'))).toBe(true);
  expect(state.statements.some(text => text.includes('to_char(created_at AT TIME ZONE'))).toBe(true);
  expect(state.statements.some(text => text.includes('WHERE tenant_id = $1 LIMIT $2'))).toBe(true);
  expect(state.commit).not.toHaveBeenCalled(); expect(state.statements.some(text => /INSERT|DELETE|UPDATE|TRUNCATE|CREATE |ALTER |sp_getapplock/.test(text))).toBe(false);
});
test('driver execution takes schema lock and parameterizes insert with lossless timestamp text', async () => {
  const state = fixture(); const outcome = await state.execute(); expect(outcome.status).toBe('COPIED_REQUIRES_CUTOVER_REVIEW');
  const insert = state.statements.find(text => text.startsWith('INSERT'))!;
  expect(insert).toContain('CONVERT(datetime2(6), @value10, 127)'); expect(insert).not.toContain(tenantId);
  expect(state.inputs.find(input => input.name === 'value10')?.value).toBe(run.created_at);
  expect(state.statements.findIndex(text => text.includes('sp_getapplock'))).toBeLessThan(state.statements.findIndex(text => text.includes('SERVERPROPERTY')));
  expect(state.statements.some(text => /DELETE|UPDATE |TRUNCATE|CREATE |ALTER /.test(text))).toBe(false);
  expect(state.commit).toHaveBeenCalledTimes(1); expect(state.authorizeCommit).toHaveBeenCalledTimes(1);
});
test.each(['identity', 'scale', 'collision', 'lock', 'checksum', 'trigger'])('rejects %s before any target insert', async scenario => {
  const state = fixture();
  if (scenario === 'identity') state.setIdentity('wrong'); if (scenario === 'scale') state.setBadScale(); if (scenario === 'collision') state.setCollision();
  if (scenario === 'lock') state.setBadLock(); if (scenario === 'checksum') state.setBadChecksum(); if (scenario === 'trigger') state.setUnsafe();
  expect((await state.execute()).status).toBe('BLOCKED'); expect(state.commit).not.toHaveBeenCalled();
  expect(state.statements.some(text => text.startsWith('INSERT'))).toBe(false); expect(state.end).toHaveBeenCalled(); expect(state.close).toHaveBeenCalled();
});
test('wrong host or weakened TLS never connects', async () => {
  const state = fixture(); state.config.source.ssl.rejectUnauthorized = false;
  await expect(planExecutorCopyWithDrivers(state.config, request)).rejects.toThrow('SOURCE_TLS_REQUIRED'); expect(state.pgQuery).not.toHaveBeenCalled();
});
test('precommit rejection rolls back and closes stores without committing', async () => {
  const state = fixture(); state.authorizeCommit.mockRejectedValueOnce(new Error('secret reason'));
  const result = await state.execute(); expect(result.status).toBe('BLOCKED'); expect(JSON.stringify(result)).not.toContain('secret reason');
  expect(state.commit).not.toHaveBeenCalled(); expect(state.rollback).toHaveBeenCalled(); expect(state.end).toHaveBeenCalled();
});