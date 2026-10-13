import { Pool } from 'pg';
import type sql from 'mssql';
import { createExecutorPersistence, ExecutorPersistence, executorPoolConfig } from './executorPersistence';
import * as sqlPersistence from './executorPersistenceSql';

const tenantId = '11111111-1111-4111-8111-111111111111';
const correlationId = '22222222-2222-4222-8222-222222222222';
const claim = { tenantId, correlationId, runbookId: 'RB-TEST', idempotencyKey: 'test-reference',
  parametersSha256: 'a'.repeat(64), authorityId: 'test-authority', acceptanceReceipt: { verified: true } };

function fixture() {
  const query = jest.fn();
  return { query, store: new ExecutorPersistence({ query } as unknown as Pool, 'executor_test') };
}

test('database is explicit and TLS verification cannot be disabled through the URI', () => {
  const env = { EXECUTOR_PG_CONNECTION_STRING: 'postgresql://test:fixture@localhost/executor_test', EXECUTOR_PG_DATABASE: 'executor_test' };
  expect(executorPoolConfig(env)).toMatchObject({ database: 'executor_test', ssl: { rejectUnauthorized: true } });
  expect(() => executorPoolConfig({})).toThrow();
  expect(() => executorPoolConfig({ ...env, EXECUTOR_PG_DATABASE: 'wrong' })).toThrow();
  expect(() => executorPoolConfig({ ...env, EXECUTOR_PG_CONNECTION_STRING: env.EXECUTOR_PG_CONNECTION_STRING + '?sslmode=disable' })).toThrow();
});

test('checks actual database identity and schema', async () => {
  const { store, query } = fixture();
  query.mockResolvedValueOnce({ rows: [{ database: 'wrong', version: 1 }] });
  await expect(store.assertReady()).rejects.toThrow('mismatch');
  query.mockResolvedValueOnce({ rows: [{ database: 'executor_test', version: 1 }] });
  await expect(store.assertReady()).resolves.toBeUndefined();
});

test('claims atomically using parameters; duplicate claim is not retried', async () => {
  const { store, query } = fixture();
  query.mockResolvedValueOnce({ rowCount: 1 }).mockResolvedValueOnce({ rowCount: 0 });
  expect(await store.claim(claim)).toBe(true);
  expect(await store.claim(claim)).toBe(false);
  expect(query.mock.calls[0][0]).toContain('ON CONFLICT DO NOTHING');
  expect(query.mock.calls[0][1][0]).toBe(tenantId);
  expect(query.mock.calls[0][0]).not.toContain('test-reference');
});

test('database failure propagates without fallback', async () => {
  const { store, query } = fixture();
  query.mockRejectedValueOnce(new Error('database unavailable'));
  await expect(store.claim(claim)).rejects.toThrow('unavailable');
  expect(query).toHaveBeenCalledTimes(1);
});

test('outcomes cannot overwrite a terminal result', async () => {
  const { store, query } = fixture();
  query.mockResolvedValueOnce({ rowCount: 0 });
  await expect(store.finish(tenantId, correlationId, 'UNKNOWN', { state: 'unknown' })).rejects.toThrow('overwrite');
  expect(query.mock.calls[0][0]).toContain("phase = 'DISPATCHING'");
});

test('read filters both tenant and correlation ID', async () => {
  const { store, query } = fixture();
  query.mockResolvedValueOnce({ rows: [] });
  expect(await store.getRun(tenantId, correlationId)).toBeNull();
  expect(query.mock.calls[0][1]).toEqual([tenantId, correlationId]);
});

test('corrupt evidence is not returned', async () => {
  const { store, query } = fixture();
  query.mockResolvedValueOnce({ rows: [{ content: Buffer.from('changed'), content_sha256: 'a'.repeat(64) }] });
  await expect(store.getArtifact(tenantId, correlationId, 'receipt')).rejects.toThrow('integrity');
});

test('reuses the existing executor connection and derives its database without a second secret', () => {
  const config = executorPoolConfig({ KORENET_PG_CONNECTION_STRING: 'postgresql://test:fixture@localhost/existing_database?sslmode=require' });
  expect(config).toMatchObject({ database: 'existing_database', ssl: { rejectUnauthorized: true }, options: '-c synchronous_commit=on' });
});

test('an explicit executor connection takes precedence without falling back on invalid configuration', () => {
  const env = { KORENET_PG_CONNECTION_STRING: 'postgresql://test:fixture@localhost/existing_database',
    EXECUTOR_PG_CONNECTION_STRING: 'postgresql://test:fixture@localhost/dedicated_database' };
  expect(executorPoolConfig(env).database).toBe('dedicated_database');
  expect(() => executorPoolConfig({ ...env, EXECUTOR_PG_CONNECTION_STRING: '' })).toThrow();
});

test.each(['', '/', '/bad%2Fname', '/bad%00name', '/bad%ZZ', '/db?sslmode=disable',
  '/db?sslmode=require&sslmode=disable', '/db?options=-c%20synchronous_commit=off'])('rejects unsafe or missing database options %s', suffix => {
  expect(() => executorPoolConfig({ KORENET_PG_CONNECTION_STRING: `postgresql://test:fixture@localhost${suffix}` })).toThrow();
});

test.each([
  {},
  { EXECUTOR_PG_CONNECTION_STRING: 'postgresql://test:fixture@localhost/executor_test' },
  { KORENET_PG_CONNECTION_STRING: 'postgresql://test:fixture@localhost/executor_test' },
])('runtime persistence requires SQL Server without a PostgreSQL fallback: %j', env => {
  expect(() => createExecutorPersistence(env, jest.fn())).toThrow();
});

test('SQL factory errors propagate without selecting a PostgreSQL store', () => {
  const env = {
    EXECUTOR_SQL_CONNECTION_STRING: 'invalid-sql-configuration',
    KORENET_PG_CONNECTION_STRING: 'postgresql://test:fixture@localhost/executor_test',
  };
  const onIdleError = jest.fn();
  const factory = jest.spyOn(sqlPersistence, 'createSqlExecutorPersistence')
    .mockImplementationOnce(() => { throw new Error('SQL unavailable'); });
  try {
    expect(() => createExecutorPersistence(env, onIdleError)).toThrow('SQL unavailable');
    expect(factory).toHaveBeenCalledWith(env, onIdleError);
    expect(factory).toHaveBeenCalledTimes(1);
  } finally {
    factory.mockRestore();
  }
});

test('SQL configuration uses encrypted connections and the explicit database', () => {
  expect(sqlPersistence.executorSqlConfig({
    EXECUTOR_SQL_CONNECTION_STRING: 'Server=tcp:sql.example.test,1433;Database=executor_test;',
    EXECUTOR_SQL_DATABASE: 'executor_test',
  })).toMatchObject({
    server: 'sql.example.test', port: 1433, database: 'executor_test',
    options: { encrypt: true, trustServerCertificate: false, connectTimeout: 15000 },
    authentication: { type: 'azure-active-directory-default' },
  });
});

test.each([
  'Encrypt=false', 'TrustServerCertificate=true', 'Encrypt=invalid',
  'User ID=fixture', 'Password=fixture', 'User ID=;Password=fixture',
  'Connection Timeout=0', 'Connection Timeout=-1', 'Connection Timeout=invalid',
  'Connection Timeout=121', 'Server=sql.example.test,0',
  'Server=sql.example.test,65536', 'Server=sql.example.test,invalid',
  'Server=sql.example.test,1433,extra',
])('SQL configuration rejects unsafe options: %s', suffix => {
  expect(() => sqlPersistence.executorSqlConfig({
    EXECUTOR_SQL_CONNECTION_STRING: `Server=sql.example.test;Database=executor_test;${suffix}`,
  })).toThrow();
});

test('SQL configuration does not substitute the platform connection for invalid executor configuration', () => {
  const env = { KORENET_SQL_CONNECTION_STRING: 'Server=sql.example.test;Database=executor_test;' };
  expect(sqlPersistence.executorSqlConfig(env).database).toBe('executor_test');
  expect(() => sqlPersistence.executorSqlConfig({ ...env, EXECUTOR_SQL_CONNECTION_STRING: '' })).toThrow();
  expect(() => sqlPersistence.executorSqlConfig({ ...env, EXECUTOR_SQL_DATABASE: 'wrong' })).toThrow();
});

function sqlFixture() {
  const query = jest.fn();
  const input = jest.fn();
  const request = { query, input };
  input.mockReturnValue(request);
  const pool = { connected: true, connect: jest.fn(), request: jest.fn(() => request) };
  return { query, input, pool,
    store: new sqlPersistence.SqlExecutorPersistence(pool as unknown as sql.ConnectionPool, 'executor_test') };
}

test('SQL readiness verifies the actual database identity and schema version', async () => {
  const { store, query } = sqlFixture();
  query.mockResolvedValueOnce({ recordset: [{ db_name: 'wrong', version: 1 }] });
  await expect(store.assertReady()).rejects.toThrow('mismatch');
  query.mockResolvedValueOnce({ recordset: [{ db_name: 'executor_test', version: 1 }] });
  await expect(store.assertReady()).resolves.toBeUndefined();
});

test('SQL connection failures block readiness without retry or fallback', async () => {
  const { store, pool, query } = sqlFixture();
  pool.connected = false;
  pool.connect.mockRejectedValueOnce(new Error('SQL unavailable'));
  await expect(store.assertReady()).rejects.toThrow('SQL unavailable');
  expect(pool.connect).toHaveBeenCalledTimes(1);
  expect(query).not.toHaveBeenCalled();
});

test('SQL reads bind tenant and correlation IDs instead of interpolating identifiers', async () => {
  const { store, input, query } = sqlFixture();
  query.mockResolvedValueOnce({ recordset: [] });
  expect(await store.getRun(tenantId, correlationId)).toBeNull();
  expect(input).toHaveBeenCalledWith('tenantId', expect.anything(), tenantId);
  expect(input).toHaveBeenCalledWith('correlationId', expect.anything(), correlationId);
  expect(query.mock.calls[0][0]).toContain('tenant_id = @tenantId AND correlation_id = @correlationId');
  expect(query.mock.calls[0][0]).not.toContain(tenantId);
});

test('SQL terminal outcomes cannot overwrite completed or missing claims', async () => {
  const { store, query } = sqlFixture();
  query.mockResolvedValueOnce({ rowsAffected: [0] });
  await expect(store.finish(tenantId, correlationId, 'UNKNOWN', { state: 'unknown' })).rejects.toThrow('overwrite');
  expect(query.mock.calls[0][0]).toContain("phase = 'DISPATCHING'");
});

test('SQL evidence integrity failures block artifact reads', async () => {
  const { store, query } = sqlFixture();
  query.mockResolvedValueOnce({ recordset: [{ content: Buffer.from('changed'), content_sha256: 'a'.repeat(64) }] });
  await expect(store.getArtifact(tenantId, correlationId, 'receipt')).rejects.toThrow('integrity');
});