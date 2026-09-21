import { Pool } from 'pg';
import { ExecutorPersistence, executorPoolConfig } from './executorPersistence';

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