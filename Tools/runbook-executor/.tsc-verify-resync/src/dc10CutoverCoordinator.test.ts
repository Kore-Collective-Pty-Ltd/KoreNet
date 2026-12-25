import { coordinateDc10Cutover, dc10HttpsControls, Dc10Controls, Dc10Parameters } from './dc10CutoverCoordinator';
import { DC10_AUTHORITY_CUTOVER_RUNBOOK_ID } from './dc10AuthorityCutoverRunbook';

const input: Dc10Parameters = {
  tenantId: '11111111-1111-4111-8111-111111111111', correlationId: '22222222-2222-4222-8222-222222222222',
  idempotencyKey: 'test-cutover', domains: ['PAYMENT_LIFECYCLE'], burnInMinutes: 30,
  backupEvidenceSha256: 'a'.repeat(64), schemaReadinessEvidenceSha256: 'b'.repeat(64),
  phase2SeveranceEvidenceId: 'test-phase2', expectedRegistrySha256: 'c'.repeat(64),
};
const phrase = `CONFIRM RUNBOOK EXECUTION: ${DC10_AUTHORITY_CUTOVER_RUNBOOK_ID}`;
const details = {
  authorizationVerified: true, pnrAllowed: true, killSwitchClear: true, backupVerified: true,
  schemaVerified: true, phase2Verified: true, exclusiveLeaseHeld: true, durableCheckpointVerified: true,
  rollbackVerified: true, allWritersQuiesced: true, inFlightMutations: 0, settleWindowSeconds: 60,
  driftRows: 0, unresolvedDifferences: 0, financialReconciliationPassed: true,
  writerAuthority: 'SQL:korenet-sql', registryCompareAndSwapVerified: true,
  observedSeconds: 1800, dataLossFindings: 0, postgresReadOnly: true, allWritersResumed: true,
};
function fixture() {
  const invoke = jest.fn(async (phase: string) => ({ tenantId: input.tenantId, correlationId: input.correlationId,
    phase, status: 'PASS', domains: input.domains, evidenceSha256: 'd'.repeat(64),
    details: { ...details, writerAuthority: phase === 'restore-authority' ? 'POSTGRESQL:korenetprog' : details.writerAuthority } }));
  const audit = jest.fn(async () => undefined);
  return { invoke, audit };
}
test('cutover executes each phase once in strict order', async () => {
  const controls = fixture();
  expect((await coordinateDc10Cutover(input, phrase, controls)).status).toBe('CUTOVER_VERIFIED');
  expect(controls.invoke.mock.calls.map(call => call[0])).toEqual([
    'validate', 'stage-rollback', 'freeze', 'final-sync', 'reconcile', 'flip', 'burn-in',
  ]);
  expect(controls.audit).toHaveBeenCalledTimes(14);
});
test('rollback reverse-syncs before restoring authority and resuming writers', async () => {
  const controls = fixture();
  expect((await coordinateDc10Cutover(input, phrase, controls, 'rollback')).status).toBe('ROLLBACK_VERIFIED');
  expect(controls.invoke.mock.calls.map(call => call[0])).toEqual([
    'validate', 'rollback-freeze', 'reverse-sync', 'reconcile', 'restore-authority', 'resume-postgres',
  ]);
});
test('missing confirmation performs no calls', async () => {
  const controls = fixture();
  await expect(coordinateDc10Cutover(input, 'continue', controls)).rejects.toThrow('confirmation');
  expect(controls.invoke).not.toHaveBeenCalled();
});
test('ambiguous mutation stops without retry or automatic unfreeze', async () => {
  const controls = fixture();
  controls.invoke.mockImplementationOnce(async () => { throw new Error('unknown outcome'); });
  await expect(coordinateDc10Cutover(input, phrase, controls)).rejects.toThrow('unknown outcome');
  expect(controls.invoke).toHaveBeenCalledTimes(1);
  expect(controls.audit).toHaveBeenLastCalledWith(expect.objectContaining({ automaticRetry: false, automaticUnfreeze: false }));
});
test('HTTPS adapter refuses plaintext and missing authorization', () => {
  const audit: Dc10Controls['audit'] = async () => undefined;
  expect(() => dc10HttpsControls({ endpoint: 'http://control.test', authorization: 'test', approvalEnvelope: {}, audit })).toThrow('HTTPS');
  expect(() => dc10HttpsControls({ endpoint: 'https://control.test', authorization: '', approvalEnvelope: {}, audit })).toThrow('authorization');
});

test.each([
  { phase: 'validate', change: { pnrAllowed: false } },
  { phase: 'validate', change: { killSwitchClear: false } },
  { phase: 'validate', change: { durableCheckpointVerified: false } },
  { phase: 'stage-rollback', change: { rollbackVerified: false } },
  { phase: 'freeze', change: { allWritersQuiesced: false } },
  { phase: 'freeze', change: { settleWindowSeconds: 59 } },
  { phase: 'freeze', change: { inFlightMutations: 1 } },
  { phase: 'final-sync', change: { driftRows: 1 } },
  { phase: 'reconcile', change: { financialReconciliationPassed: false } },
  { phase: 'flip', change: { writerAuthority: 'POSTGRESQL:korenetprog' } },
  { phase: 'flip', change: { registryCompareAndSwapVerified: false } },
  { phase: 'burn-in', change: { observedSeconds: 1799 } },
  { phase: 'burn-in', change: { dataLossFindings: 1 } },
  { phase: 'burn-in', change: { postgresReadOnly: false } },
])('rejects invalid measured evidence for $phase', async ({ phase: failingPhase, change }) => {
  const controls = fixture();
  const original = controls.invoke.getMockImplementation()!;
  controls.invoke.mockImplementation(async phase => {
    const evidence = await original(phase);
    return phase === failingPhase ? { ...evidence, details: { ...evidence.details, ...change } } : evidence;
  });
  await expect(coordinateDc10Cutover(input, phrase, controls)).rejects.toThrow('DC10');
  expect(controls.invoke.mock.calls.at(-1)?.[0]).toBe(failingPhase);
});

test('cross-tenant evidence halts before any follow-on phase', async () => {
  const controls = fixture();
  const original = controls.invoke.getMockImplementation()!;
  controls.invoke.mockImplementation(async phase => ({ ...await original(phase), tenantId: input.correlationId }));
  await expect(coordinateDc10Cutover(input, phrase, controls)).rejects.toThrow('binding');
  expect(controls.invoke).toHaveBeenCalledTimes(1);
});

test('rollback cannot unfreeze writers after failed reverse reconciliation', async () => {
  const controls = fixture();
  const original = controls.invoke.getMockImplementation()!;
  controls.invoke.mockImplementation(async phase => {
    const evidence = await original(phase);
    return phase === 'reverse-sync' ? { ...evidence, details: { ...evidence.details, driftRows: 1 } } : evidence;
  });
  await expect(coordinateDc10Cutover(input, phrase, controls, 'rollback')).rejects.toThrow('drift');
  expect(controls.invoke.mock.calls.map(call => call[0])).not.toContain('resume-postgres');
});

test('HTTP failure is not retried and redirect forwarding is prohibited', async () => {
  const transport = jest.fn(async () => new Response('', { status: 503 }));
  const controls = dc10HttpsControls({ endpoint: 'https://control.test/approved-endpoint',
    authorization: 'Bearer test-fixture', approvalEnvelope: { fixture: true },
    audit: async () => undefined, transport: transport as typeof fetch });
  await expect(controls.invoke('validate', input, [], 'cutover')).rejects.toThrow('HTTP 503');
  expect(transport).toHaveBeenCalledTimes(1);
  expect(transport).toHaveBeenCalledWith(expect.any(URL), expect.objectContaining({
    method: 'POST', redirect: 'error', headers: expect.objectContaining({ 'X-Tenant-ID': input.tenantId }),
  }));
});
