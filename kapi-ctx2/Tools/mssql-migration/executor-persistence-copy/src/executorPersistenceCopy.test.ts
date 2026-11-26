import { bindGovernedExecutorPersistenceCopy, COPY_TABLES, CopyDependencies, CopyOutcome, CopyRow, CopyTable,
  copyHash, copyRequestSha256, copyUtc, planExecutorPersistenceCopy, ValidatedCopyRequest } from './executorPersistenceCopy';

const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const correlationId = '12345678-1234-4234-8234-123456789abc';
const request: ValidatedCopyRequest = { tenantId, correlationId, causationId: correlationId, expectedTargetSchemaSha256: 'd'.repeat(64), maxRowsPerTable: 10, maxBytes: 65536, maxDurationMs: 60000 };
const stamp = '2026-10-16T12:34:56.123456Z';
const run: CopyRow = { tenant_id: tenantId, correlation_id: correlationId, runbook_id: 'RB-TEST',
  idempotency_key_sha256: 'a'.repeat(64), parameters_sha256: 'b'.repeat(64), authority_id: 'operator',
  acceptance_receipt: '{"sequence":9007199254740993}', phase: 'COMPLETED', result: '{ "ok": true }',
  result_sha256: copyHash('{ "ok": true }'), created_at: stamp, recorded_at: stamp };
function fixture() {
  const data = Object.fromEntries(Object.keys(COPY_TABLES).map(table => [table, []])) as unknown as Record<CopyTable, CopyRow[]>;
  data.runs = [{ ...run }];
  const copied = Object.fromEntries(Object.keys(COPY_TABLES).map(table => [table, []])) as unknown as Record<CopyTable, CopyRow[]>;
  const events: CopyOutcome[] = [];
  const dependencies: CopyDependencies = {
    source: { open: jest.fn(), read: jest.fn(async table => data[table]), rollbackAndClose: jest.fn() },
    target: { open: jest.fn(), read: jest.fn(async table => copied[table]), insert: jest.fn(async (table, row) => { copied[table].push({ ...row }); }),
      commit: jest.fn(), validateKeys: jest.fn(), rollbackAndClose: jest.fn(), close: jest.fn() },
    emit: jest.fn(async event => { events.push({ ...event }); }),
  };
  const review = { signedRequestSha256: '', approvalReference: 'approved-dispatch-reference',
    writerFreezeReviewReference: 'reviewed-both-stores-and-other-writers', writerFreezeEvidenceSha256: 'c'.repeat(64) };
  review.signedRequestSha256 = copyRequestSha256(request, review);
  const authorize = jest.fn(async () => undefined);
  const execute = () => bindGovernedExecutorPersistenceCopy({ authorize, authorizeCommit: authorize, adapters: () => dependencies })({ dispatch: 'trusted-host' }, request, review);
  return { data, copied, dependencies, review, authorize, execute, events };
}
test('default planning reads only and closes both transactions', async () => {
  const { dependencies } = fixture();
  const result = await planExecutorPersistenceCopy(dependencies, request);
  expect(result.status).toBe('PLANNED');
  expect(dependencies.target.insert).not.toHaveBeenCalled(); expect(dependencies.target.commit).not.toHaveBeenCalled();
  expect(dependencies.source.rollbackAndClose).toHaveBeenCalled(); expect(dependencies.target.rollbackAndClose).toHaveBeenCalled();
});
test('copy preserves raw outcome, receipt numbers and microseconds, reproof precedes commit', async () => {
  const { dependencies, copied, execute } = fixture();
  const result = await execute();
  expect(result.status).toBe('COPIED_REQUIRES_CUTOVER_REVIEW'); expect(result.authorityCutover).toBe(false); expect(result.nonceReplayProven).toBe(false);
  expect(copied.runs).toEqual([run]);
  expect(dependencies.source.read).toHaveBeenCalledTimes(10); expect(dependencies.target.read).toHaveBeenCalledTimes(10);
  expect(dependencies.target.commit).toHaveBeenCalledTimes(1);
});
test('identical replay is insert-free', async () => {
  const fixtureData = fixture(); fixtureData.copied.runs.push({ ...run });
  expect((await fixtureData.execute()).status).toBe('COPIED_REQUIRES_CUTOVER_REVIEW');
  expect(fixtureData.dependencies.target.insert).not.toHaveBeenCalled();
});
test.each(['DISPATCHING', 'ACCEPTED', 'UNKNOWN'])('rejects unresolved phase %s without inserts', async phase => {
  const { data, execute, dependencies } = fixture(); data.runs[0].phase = phase;
  expect((await execute()).code).toBe('UNRESOLVED_EXECUTION'); expect(dependencies.target.insert).not.toHaveBeenCalled();
});
test('target conflict blocks the entire copy before mutation', async () => {
  const { copied, execute, dependencies } = fixture(); copied.runs.push({ ...run, authority_id: 'different' });
  expect((await execute()).code).toBe('TARGET_CONFLICT'); expect(dependencies.target.insert).not.toHaveBeenCalled();
});
test('failed parity proof rolls back target and source', async () => {
  const { dependencies, execute } = fixture(); (dependencies.target.insert as jest.Mock).mockImplementation(async () => undefined);
  expect((await execute()).code).toBe('REPROOF_COUNT'); expect(dependencies.target.commit).not.toHaveBeenCalled();
  expect(dependencies.target.rollbackAndClose).toHaveBeenCalled(); expect(dependencies.source.rollbackAndClose).toHaveBeenCalled();
});
test('commit transport failure is UNKNOWN, never retried', async () => {
  const { dependencies, execute } = fixture(); (dependencies.target.commit as jest.Mock).mockRejectedValue(new Error('secret driver text'));
  const result = await execute(); expect(result.status).toBe('UNKNOWN'); expect(JSON.stringify(result)).not.toContain('secret driver text');
  expect(dependencies.target.commit).toHaveBeenCalledTimes(1);
});
test('binding mismatch and rejected host authorization never open stores', async () => {
  const { dependencies, review, authorize } = fixture();
  const execute = bindGovernedExecutorPersistenceCopy({ authorize, authorizeCommit: authorize, adapters: () => dependencies });
  await expect(execute({}, { ...request, maxRowsPerTable: 9 }, review)).rejects.toThrow('REVIEW_REQUEST_BINDING');
  authorize.mockRejectedValueOnce(new Error('denied'));
  await expect(execute({}, request, review)).rejects.toThrow('HOST_AUTHORIZATION_REJECTED'); expect(dependencies.source.open).not.toHaveBeenCalled();
});
test('content integrity failure is pre-write', async () => {
  const { data, execute, dependencies } = fixture(); data.runs[0].result = '{}';
  expect((await execute()).code).toBe('CONTENT_HASH_MISMATCH'); expect(dependencies.target.insert).not.toHaveBeenCalled();
});
test.each([new Date(), '2026-10-16T12:34:56.1234567Z', '2026-02-30T00:00:00Z', '2026-10-16T12:34:56+02:00'])('rejects lossy or invalid timestamp %s', value => {
  expect(() => copyUtc(value)).toThrow();
});
test('normalizes zero seventh digit without losing microseconds', () => { expect(copyUtc(`${stamp.slice(0, -1)}0Z`)).toBe(stamp); });

test('copies all five tables with GUIDs, references, artifact and bundle bytes unchanged', async () => {
  const { data, copied, execute, dependencies } = fixture();
  const binary = Buffer.from([0, 255, 128, 1, 0, 10]), bundle = Buffer.from('{ "signed" : "original bytes" }');
  data.artifacts = [{ tenant_id: tenantId, correlation_id: correlationId, name: 'receipt.bin', content: binary,
    content_sha256: copyHash(binary), recorded_at: stamp }];
  data.operation_claims = [{ tenant_id: tenantId, correlation_id: correlationId, runbook_id: 'RB-TEST', reference_sha256: 'e'.repeat(64),
    idempotency_id: correlationId, payload_sha256: 'f'.repeat(64), binding_sha256: 'a'.repeat(64), recorded_at: stamp }];
  data.evidence_exports = [{ tenant_id: tenantId, bundle_sha256: copyHash(bundle), deployment_uid: correlationId,
    export_correlation_id: correlationId, exported_at: stamp, imported_at: stamp, raw_bundle: bundle }];
  data.historical_evidence = [{ tenant_id: tenantId, bundle_sha256: copyHash(bundle), deployment_uid: correlationId,
    pod_uid: correlationId, source_path: '/evidence/original.bin', content_sha256: copyHash(binary), content: binary }];
  expect((await execute()).status).toBe('COPIED_REQUIRES_CUTOVER_REVIEW');
  expect(copied).toEqual(data); expect(dependencies.target.insert).toHaveBeenCalledTimes(5);
  expect(copied.artifacts[0].content).not.toBe(binary);
});
test.each(['tenant', 'column', 'duplicate', 'idempotency', 'parent', 'receipt'])('rejects %s constraint before inserts', async scenario => {
  const { data, execute, dependencies } = fixture();
  if (scenario === 'tenant') data.runs[0].tenant_id = correlationId;
  if (scenario === 'column') delete data.runs[0].created_at;
  if (scenario === 'duplicate') data.runs.push({ ...run });
  if (scenario === 'idempotency') data.runs.push({ ...run, correlation_id: tenantId });
  if (scenario === 'parent') data.artifacts.push({ tenant_id: tenantId, correlation_id: tenantId, name: 'orphan',
    content: Buffer.from('bytes'), content_sha256: copyHash('bytes'), recorded_at: stamp });
  if (scenario === 'receipt') data.runs[0].acceptance_receipt = 'invalid';
  expect((await execute()).status).toBe('BLOCKED'); expect(dependencies.target.insert).not.toHaveBeenCalled();
});
test('source reproof mutation blocks commit even if target matched initial rows', async () => {
  const { dependencies, execute, data } = fixture(); let reads = 0;
  (dependencies.source.read as jest.Mock).mockImplementation(async (table: CopyTable) => {
    reads++; return table === 'runs' && reads > 5 ? [{ ...run, authority_id: 'changed' }] : data[table];
  });
  expect((await execute()).code).toBe('REPROOF_CONTENT'); expect(dependencies.target.commit).not.toHaveBeenCalled();
});
test('precommit audit failure blocks commit and is sanitized', async () => {
  const { dependencies, execute } = fixture(); (dependencies.emit as jest.Mock).mockRejectedValueOnce(new Error('secret audit text'));
  const outcome = await execute(); expect(outcome.status).toBe('BLOCKED'); expect(JSON.stringify(outcome)).not.toContain('secret audit text');
  expect(dependencies.target.commit).not.toHaveBeenCalled();
});
test('authorization revoked before commit rolls back the copy without leaking rejection details', async () => {
  const { dependencies, execute, authorize } = fixture();
  authorize.mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('private revocation details'));
  const outcome = await execute();
  expect(authorize).toHaveBeenCalledTimes(2);
  expect(outcome.status).toBe('BLOCKED');
  expect(outcome.phase).toBe('PRECOMMIT');
  expect(JSON.stringify(outcome)).not.toContain('private revocation details');
  expect(dependencies.target.commit).not.toHaveBeenCalled();
  expect(dependencies.target.rollbackAndClose).toHaveBeenCalledTimes(1);
  expect(dependencies.source.rollbackAndClose).toHaveBeenCalledTimes(1);
});
test.each(['source-open', 'source-cleanup', 'target-cleanup'])('attempts both cleanups after %s failure', async scenario => {
  const { dependencies, execute } = fixture();
  if (scenario === 'source-open') (dependencies.source.open as jest.Mock).mockRejectedValueOnce(new Error('credential text'));
  if (scenario === 'source-cleanup') (dependencies.source.rollbackAndClose as jest.Mock).mockRejectedValueOnce(new Error('credential text'));
  if (scenario === 'target-cleanup') (dependencies.target.close as jest.Mock).mockRejectedValueOnce(new Error('credential text'));
  const outcome = await execute(); expect(outcome.status).toBe(scenario === 'source-open' ? 'BLOCKED' : 'UNKNOWN');
  expect(JSON.stringify(outcome)).not.toContain('credential text'); expect(dependencies.source.rollbackAndClose).toHaveBeenCalled();
  if (scenario === 'source-open') expect(dependencies.target.rollbackAndClose).toHaveBeenCalled(); else expect(dependencies.target.close).toHaveBeenCalled();
});
test('row and byte bounds prevent mutation', async () => {
  for (const bound of ['rows', 'bytes']) {
    const { dependencies, data } = fixture();
    if (bound === 'rows') data.runs = Array.from({ length: 11 }, () => ({ ...run }));
    const result = await planExecutorPersistenceCopy(dependencies, { ...request, maxBytes: bound === 'bytes' ? 1 : request.maxBytes });
    expect(result.code).toBe(bound === 'rows' ? 'ROW_LIMIT' : 'BYTE_LIMIT'); expect(dependencies.target.insert).not.toHaveBeenCalled();
  }
});