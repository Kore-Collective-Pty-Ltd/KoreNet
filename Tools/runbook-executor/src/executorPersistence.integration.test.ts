import { createHash, randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { Pool } from 'pg';
import { ExecutorPersistence } from './executorPersistence';
import { importExecutorEvidence } from './executorEvidenceImport';
import { migrateExecutorSchema } from './executorSchemaMigration';

const connectionString = process.env['EXECUTOR_TEST_PG_URL'];
const integration = connectionString ? describe : describe.skip;

integration('executor persistence on isolated PostgreSQL', () => {
  let pool: Pool;
  let store: ExecutorPersistence;
  const tenantId = randomUUID();
  const schema = readFileSync(path.join(__dirname, '..', 'runtime', 'executor-persistence.sql'), 'utf8');
  const claim = () => ({ tenantId, correlationId: randomUUID(), runbookId: 'RB-INTEGRATION-TEST',
    idempotencyKey: randomUUID(), parametersSha256: 'a'.repeat(64), authorityId: 'test-authority', acceptanceReceipt: { test: true } });
  beforeAll(async () => {
    const url = new URL(connectionString!);
    if (url.hostname !== '127.0.0.1' || url.pathname !== '/executor_test') throw new Error('Integration database must be local executor_test');
    pool = new Pool({ connectionString, ssl: false, max: 12 });
    store = new ExecutorPersistence(pool, 'executor_test');
    await pool.query(schema);
    await store.assertReady();
  });
  afterAll(async () => { await pool?.end(); });

  test('migration is checksum-bound, repeatable and preserves existing records', async () => {
    const input = claim();
    await store.claim(input);
    expect(await migrateExecutorSchema(pool, 'executor_test', schema)).toMatchObject({ applied: true, verified: true });
    expect(await migrateExecutorSchema(pool, 'executor_test', schema)).toMatchObject({ applied: false, verified: true });
    expect(await store.getRun(tenantId, input.correlationId)).toMatchObject({ phase: 'DISPATCHING' });
    await expect(migrateExecutorSchema(pool, 'executor_test', schema.replace('COMMIT;', 'SELECT 1;\nCOMMIT;'))).rejects.toThrow('checksum');
    await expect(migrateExecutorSchema(pool, 'wrong_database', schema)).rejects.toThrow('identity');
    expect(await store.getRun(tenantId, input.correlationId)).toMatchObject({ phase: 'DISPATCHING' });
  });

  test('schema can be applied repeatedly without losing records', async () => {
    const input = claim();
    await store.claim(input);
    await pool.query(schema);
    expect(await store.getRun(tenantId, input.correlationId)).toMatchObject({ phase: 'DISPATCHING' });
  });

  test('historical imports retain lineage, are idempotent and roll back on conflict', async () => {
    const deploymentUid = randomUUID();
    const pod = { name: 'historical-pod', uid: randomUUID(), node: 'test-node', imageID: 'test-image', restartCount: 0 };
    const digest = (content: Buffer) => createHash('sha256').update(content).digest('hex');
    const source = (value: string) => {
      const content = Buffer.from(value);
      return Buffer.from(JSON.stringify({
        version: 1, context: 'akskoreneet', namespace: 'korenet-copilot', deployment: 'mcp-runbook-executor',
        root: '/var/lib/runbook-executor/evidence', correlationId: randomUUID(), timestampUtc: '2026-09-13T12:00:00Z',
        quiescenceAttested: true, inventory: { deploymentUid, deploymentResourceVersion: '1', pods: [pod] },
        exports: [{ pod, files: [{ path: 'original/receipt.json', size: content.length, sha256: digest(content), data: content.toString('base64') }] }],
      }));
    };
    const raw = source('original');
    const options = { pool, database: 'executor_test', tenantId, raw, expectedSha256: digest(raw), expectedDeploymentUid: deploymentUid };
    expect(await importExecutorEvidence(options)).toMatchObject({ verified: true, fileCopies: 1 });
    expect(await importExecutorEvidence(options)).toMatchObject({ verified: true, fileCopies: 1 });
    const files = await pool.query('SELECT pod_uid, source_path, content FROM executor_persistence.historical_evidence WHERE tenant_id = $1 AND bundle_sha256 = $2', [tenantId, digest(raw)]);
    expect(files.rows).toEqual([{ pod_uid: pod.uid, source_path: 'original/receipt.json', content: Buffer.from('original') }]);
    const conflicting = source('changed');
    await expect(importExecutorEvidence({ ...options, raw: conflicting, expectedSha256: digest(conflicting) })).rejects.toThrow('Conflicting');
    const absent = await pool.query('SELECT bundle_sha256 FROM executor_persistence.evidence_exports WHERE tenant_id = $1 AND bundle_sha256 = $2', [tenantId, digest(conflicting)]);
    expect(absent.rowCount).toBe(0);
    const otherTenant = randomUUID();
    expect(await importExecutorEvidence({ ...options, tenantId: otherTenant })).toMatchObject({ verified: true });
    const isolated = await pool.query('SELECT tenant_id FROM executor_persistence.evidence_exports WHERE tenant_id = $1 AND bundle_sha256 = $2', [otherTenant, digest(raw)]);
    expect(isolated.rows).toEqual([{ tenant_id: otherTenant }]);
    await expect(importExecutorEvidence({ ...options, database: 'wrong_database' })).rejects.toThrow('identity');
  });

  test('concurrent replicas commit exactly one invocation claim', async () => {
    const input = claim();
    const claims = await Promise.all(Array.from({ length: 20 }, () => store.claim(input)));
    expect(claims.filter(Boolean)).toHaveLength(1);
    expect(await store.claim({ ...input, correlationId: randomUUID() })).toBe(false);
  });

  test('operation references and idempotency IDs remain unique across invocations', async () => {
    const first = claim();
    const second = claim();
    await store.claim(first);
    await store.claim(second);
    const operation = { tenantId, correlationId: first.correlationId, runbookId: first.runbookId,
      reference: randomUUID(), idempotencyId: randomUUID(), payloadSha256: 'b'.repeat(64), bindingSha256: 'c'.repeat(64) };
    const winners = await Promise.all(Array.from({ length: 10 }, () => store.claimOperation(operation)));
    expect(winners.filter(Boolean)).toHaveLength(1);
    expect(await store.claimOperation({ ...operation, correlationId: second.correlationId, reference: randomUUID() })).toBe(false);
    expect(await store.claimOperation({ ...operation, correlationId: second.correlationId, idempotencyId: randomUUID() })).toBe(false);
    expect(await store.claimOperation({ ...operation, correlationId: randomUUID(), reference: randomUUID(), idempotencyId: randomUUID() })).toBe(false);
  });

  test('unresolved runs can be recovered without executing them', async () => {
    const isolatedTenant = randomUUID();
    const input = { ...claim(), tenantId: isolatedTenant };
    await store.claim(input);
    expect(await store.unresolved(isolatedTenant)).toEqual([expect.objectContaining({ correlation_id: input.correlationId, phase: 'DISPATCHING' })]);
    expect(await store.unresolved(randomUUID())).toEqual([]);
    await store.finish(isolatedTenant, input.correlationId, 'COMPLETED', { verified: true });
    expect(await store.unresolved(isolatedTenant)).toEqual([]);
  });

  test('a new connection recovers committed evidence and UNKNOWN outcome', async () => {
    const input = claim();
    await store.claim(input);
    const content = Buffer.from([0, 1, 255, 100]);
    await store.putArtifact(tenantId, input.correlationId, 'bank-response', content);
    await store.finish(tenantId, input.correlationId, 'UNKNOWN', { submissionAttempted: true, amount: '1.00' });
    const restartedPool = new Pool({ connectionString, ssl: false });
    try {
      const restarted = new ExecutorPersistence(restartedPool, 'executor_test');
      expect(await restarted.getArtifact(tenantId, input.correlationId, 'bank-response')).toEqual(content);
      expect(await restarted.getRun(tenantId, input.correlationId)).toMatchObject({ phase: 'UNKNOWN', result: { amount: '1.00' } });
      expect(await restarted.claim(input)).toBe(false);
      expect(await restarted.getRun(randomUUID(), input.correlationId)).toBeNull();
      expect(await restarted.getArtifact(randomUUID(), input.correlationId, 'bank-response')).toBeNull();
    } finally { await restartedPool.end(); }
  });

  test('evidence is immutable and terminal outcomes cannot be overwritten', async () => {
    const input = claim();
    await store.claim(input);
    await store.putArtifact(tenantId, input.correlationId, 'receipt', Buffer.from('original'));
    await expect(store.putArtifact(tenantId, input.correlationId, 'receipt', Buffer.from('changed'))).rejects.toThrow('Conflicting');
    await store.finish(tenantId, input.correlationId, 'ACCEPTED', { job: 'queued-not-completed' });
    await expect(store.finish(tenantId, input.correlationId, 'COMPLETED', {})).rejects.toThrow('overwrite');
  });

  test('tampered result fails integrity validation', async () => {
    const input = claim();
    await store.claim(input);
    await store.finish(tenantId, input.correlationId, 'UNKNOWN', { state: 'unknown' });
    await pool.query('UPDATE executor_persistence.runs SET result = $3 WHERE tenant_id = $1 AND correlation_id = $2',
      [tenantId, input.correlationId, '{"tampered":true}']);
    await expect(store.getRun(tenantId, input.correlationId)).rejects.toThrow('integrity');
  });
});