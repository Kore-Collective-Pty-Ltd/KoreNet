import { createHash } from 'node:crypto';
import { verifyExecutorSqlCutover } from './executorSqlCutoverVerification';

const tenantId = '11111111-1111-4111-8111-111111111111';
const correlationId = '22222222-2222-4222-8222-222222222222';
const run = {
  tenant_id: tenantId, correlation_id: correlationId, runbook_id: 'RB-TEST',
  idempotency_key_sha256: 'a'.repeat(64), parameters_sha256: 'b'.repeat(64),
  authority_id: 'test-authority', acceptance_receipt: { verified: true, version: 1 },
  phase: 'DISPATCHING', result: null, result_sha256: null,
  created_at: '2026-10-11T00:00:00.123456Z', recorded_at: null,
};

function readers(sourceRows: Record<string, unknown>[] = [run], targetRows: Record<string, unknown>[] = [run]) {
  const source = jest.fn(async (query: string) => query.includes('schema_version')
    ? [{ database: 'executor_source', version: 1 }] : query.includes('executor_persistence.runs ') ? sourceRows : []);
  const target = jest.fn(async (query: string) => query.includes('schema_version')
    ? [{ database: 'executor_target', version: 1 }] : query.includes('executor_persistence.runs ') ? targetRows : []);
  return { tenantId, correlationId, sourceDatabase: 'executor_source', targetDatabase: 'executor_target', source, target };
}

test('compares all five tables using parameterized tenant-scoped SELECTs', async () => {
  const input = readers();
  const report = await verifyExecutorSqlCutover(input);
  expect(report.verdict).toBe('PASS');
  expect(report.tables).toHaveLength(5);
  expect(report.authorityCutover).toBe(false);
  expect(input.source).toHaveBeenCalledTimes(6);
  expect(input.target).toHaveBeenCalledTimes(6);
  for (const [query, tenant] of input.source.mock.calls as unknown as [string, string][]) {
    expect(query).toMatch(/^SELECT /);
    if (!query.includes('schema_version')) expect(query).toContain('WHERE tenant_id = $1');
    expect(query).not.toContain(tenantId);
    expect(tenant).toBe(tenantId);
  }
});

test('JSON key ordering and zero seventh fractional digit preserve parity', async () => {
  const target = { ...run, acceptance_receipt: '{"version":1,"verified":true}', created_at: '2026-10-11T00:00:00.1234560Z' };
  expect((await verifyExecutorSqlCutover(readers([run], [target]))).verdict).toBe('PASS');
});

test.each([
  { target: [] },
  { target: [{ ...run, parameters_sha256: 'c'.repeat(64) }] },
  { target: [{ ...run, phase: 'UNKNOWN' }] },
])('missing or altered claims block cutover', async ({ target }) => {
  expect((await verifyExecutorSqlCutover(readers([run], target))).verdict).toBe('BLOCKED');
});

test('duplicate keys are rejected rather than hidden by matching counts', async () => {
  await expect(verifyExecutorSqlCutover(readers([run, run], [run, run]))).rejects.toThrow('duplicate');
});

test('cross-tenant rows are rejected', async () => {
  await expect(verifyExecutorSqlCutover(readers([run], [{ ...run, tenant_id: correlationId }]))).rejects.toThrow('tenant');
});

test('timestamp precision loss is rejected', async () => {
  await expect(verifyExecutorSqlCutover(readers([run], [{ ...run, created_at: '2026-10-11T00:00:00.1234567Z' }]))).rejects.toThrow('microsecond');
});

test('database failures propagate without a fabricated report', async () => {
  const input = readers();
  input.source.mockRejectedValueOnce(new Error('source unavailable'));
  await expect(verifyExecutorSqlCutover(input)).rejects.toThrow('source unavailable');
});

test('corrupt artifacts are rejected before reconciliation', async () => {
  const content = Buffer.from('original');
  const artifact = { tenant_id: tenantId, correlation_id: correlationId, name: 'receipt', content,
    content_sha256: createHash('sha256').update('changed').digest('hex'), recorded_at: run.created_at };
  const input = readers();
  input.source.mockImplementation(async query => query.includes('schema_version')
    ? [{ database: 'executor_source', version: 1 }] : query.includes('executor_persistence.artifacts ') ? [artifact] : []);
  await expect(verifyExecutorSqlCutover(input)).rejects.toThrow('integrity');
});

test.each([
  [], [{ database: 'wrong', version: 1 }], [{ database: 'executor_target', version: 2 }],
])('wrong or missing target database identity is rejected: %j', async (...rows) => {
  const input = readers();
  input.target.mockResolvedValueOnce(rows);
  await expect(verifyExecutorSqlCutover(input)).rejects.toThrow('identity');
});
