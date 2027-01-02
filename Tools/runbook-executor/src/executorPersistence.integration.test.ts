import { createHash, randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import sql from 'mssql';
import { Pool } from './sqlFacade';
import { SqlExecutorPersistence } from './executorPersistenceSql';
import { importExecutorEvidence } from './executorEvidenceImport';

// Explicit opt-in; never inherit a deployed executor connection string.
const integration = process.env['EXECUTOR_TEST_SQL'] === '1' ? describe : describe.skip;
const TEST_DATABASE = 'executor_test';
function localConfig(): sql.config {
  const port = Number(process.env['EXECUTOR_TEST_SQL_PORT'] ?? '1433');
  const user = process.env['EXECUTOR_TEST_SQL_USER'];
  const password = process.env['EXECUTOR_TEST_SQL_PASSWORD'];
  if (!user || !password || !Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error('Local executor SQL test credentials and port are required');
  }
  return { server: '127.0.0.1', port, database: TEST_DATABASE, user, password,
    // Self-signed certificate is allowed only for this hard-coded loopback fixture.
    options: { encrypt: true, trustServerCertificate: true }, pool: { max: 12, min: 0 }, requestTimeout: 30000 };
}

integration('executor persistence on isolated SQL Server', () => {
  jest.setTimeout(60000);
  let pool: Pool;
  let sqlPool: sql.ConnectionPool;
  let store: SqlExecutorPersistence;
  const tenantId = randomUUID();
  const schema = readFileSync(path.join(__dirname, '..', 'runtime', 'executor-persistence.mssql.sql'), 'utf8');
  const claim = () => ({ tenantId, correlationId: randomUUID(), runbookId: 'RB-INTEGRATION-TEST',
    idempotencyKey: randomUUID(), parametersSha256: 'a'.repeat(64), authorityId: 'test-authority', acceptanceReceipt: { test: true } });
  beforeAll(async () => {
    const config = localConfig();
    sqlPool = new sql.ConnectionPool(config);
    await sqlPool.connect();
    const identity = await sqlPool.request().query('SELECT DB_NAME() AS db_name');
    if (identity.recordset[0]?.db_name !== TEST_DATABASE) throw new Error('Integration database must be local executor_test');
    pool = new Pool(config);
    store = new SqlExecutorPersistence(sqlPool, TEST_DATABASE);
    expect(await store.migrate(schema)).toMatchObject({ verified: true });
    await store.assertReady();
  });
  afterAll(async () => { try { await pool?.end(); } finally { await sqlPool?.close(); } });

  test('migration is checksum-bound, repeatable and preserves existing records', async () => {
    const input = claim();
    await store.claim(input);
    expect(await store.migrate(schema)).toMatchObject({ applied: false, verified: true });
    expect(await store.migrate(schema)).toMatchObject({ applied: false, verified: true });
    expect(await store.getRun(tenantId, input.correlationId)).toMatchObject({ phase: 'DISPATCHING' });
    await expect(store.migrate(schema.replace('COMMIT TRANSACTION;', 'SELECT 1;\nCOMMIT TRANSACTION;'))).rejects.toThrow('checksum');
    await expect(new SqlExecutorPersistence(sqlPool, 'wrong_database').migrate(schema)).rejects.toThrow('identity');
    expect(await store.getRun(tenantId, input.correlationId)).toMatchObject({ phase: 'DISPATCHING' });
  });

  test('schema can be applied repeatedly without losing records', async () => {
    const input = claim();
    await store.claim(input);
    expect(await store.migrate(schema)).toMatchObject({ applied: false, verified: true });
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
    const restartedPool = new sql.ConnectionPool(localConfig());
    try {
      const restarted = new SqlExecutorPersistence(restartedPool, TEST_DATABASE);
      expect(await restarted.getArtifact(tenantId, input.correlationId, 'bank-response')).toEqual(content);
      expect(await restarted.getRun(tenantId, input.correlationId)).toMatchObject({ phase: 'UNKNOWN', result: { amount: '1.00' } });
      expect(await restarted.claim(input)).toBe(false);
      expect(await restarted.getRun(randomUUID(), input.correlationId)).toBeNull();
      expect(await restarted.getArtifact(randomUUID(), input.correlationId, 'bank-response')).toBeNull();
    } finally { await restartedPool.close(); }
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
