import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import type { ApprovalEnvelope } from './approvalEnvelope';
import { runAsyncProcess } from './asyncProcess';
import { dispatchGadgetAuditBackendRepair, GADGET_BACKEND_REPAIR_ID,
  GADGET_BACKEND_REPAIR_SCRIPT, gadgetAuditBackendRepairRegistration,
  PRIME_SQL_DIAGNOSTICS_ID, primeSqlDiagnosticsRegistration,
  dispatchPrimeSqlDiagnostics } from './gadgetAuditBackendRepair';

jest.mock('./asyncProcess', () => ({ runAsyncProcess: jest.fn() }));
const run = jest.mocked(runAsyncProcess);
const cid = '11111111-1111-4111-8111-111111111111';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${GADGET_BACKEND_REPAIR_ID}`;
const approval: ApprovalEnvelope = {
  version: 1, algorithm: 'RS256', authorityId: 'test-authority', authorityRole: 'sovereign-signer',
  sourceChannel: 'test-channel', runbookId: GADGET_BACKEND_REPAIR_ID, correlationId: cid,
  parametersSha256: 'a'.repeat(64), nonce: 'test-nonce-not-for-execution',
  issuedAt: '2026-10-25T10:00:00Z', expiresAt: '2026-10-25T10:04:00Z',
  signature: 'offline-test-fixture',
};

beforeEach(() => run.mockReset());

test('Prime diagnostic registration is independent and does not imply readiness', async () => {
  expect(primeSqlDiagnosticsRegistration({}).disabledForExecution).toBe(true);
  expect(primeSqlDiagnosticsRegistration({ RUNBOOK_ENABLE_PRIME_SQL_DIAGNOSTICS: 'true' }))
    .toMatchObject({ runbookId: PRIME_SQL_DIAGNOSTICS_ID, disabledForExecution: false,
      approvalEnvelopeRequired: true, pnrPreflightRequired: true, autoRollbackOnFailure: false });
  run.mockResolvedValue({ status: 'COMPLETED', exitCode: 0, stdoutTail: '', stderrTail: '' });
  await dispatchPrimeSqlDiagnostics('/app', cid, `CONFIRM RUNBOOK EXECUTION: ${PRIME_SQL_DIAGNOSTICS_ID}`,
    { execute: true }, { ...approval, runbookId: PRIME_SQL_DIAGNOSTICS_ID }, 'test-public-key');
  expect(run).toHaveBeenCalledWith('python', [join('/app', 'Scripts/rb_prime_sql_diagnostics_001.py')],
    expect.objectContaining({ env: expect.objectContaining({
      KORENET_RUNBOOK_ID: PRIME_SQL_DIAGNOSTICS_ID,
      KORENET_APPROVAL_EXPIRES_AT: approval.expiresAt,
    }) }));
});

test('registration is disabled unless explicitly enabled; gates remain mandatory', () => {
  expect(gadgetAuditBackendRepairRegistration({}).disabledForExecution).toBe(true);
  expect(gadgetAuditBackendRepairRegistration({
    RUNBOOK_ENABLE_GADGET_AUDIT_BACKEND_REPAIR: 'TRUE',
  }).disabledForExecution).toBe(true);
  expect(gadgetAuditBackendRepairRegistration({
    RUNBOOK_ENABLE_GADGET_AUDIT_BACKEND_REPAIR: 'true',
  })).toMatchObject({
    disabledForExecution: false, approvalEnvelopeRequired: true, pnrPreflightRequired: true,
    executionIntentRequired: true, movesMoney: false, setsCustomerVisible: false,
  });
});

test('asynchronous child gets only the original verified authority context', async () => {
  const outcome = { status: 'FAILED' as const, exitCode: 1,
    stdoutTail: '{"status":"FAILED","reason":"test"}', stderrTail: '' };
  run.mockResolvedValue(outcome);
  const result = await dispatchGadgetAuditBackendRepair('/app', cid, phrase,
    { execute: false }, approval, 'test-public-key');
  expect(result).toEqual(outcome);
  expect(run).toHaveBeenCalledWith('python', [join('/app', GADGET_BACKEND_REPAIR_SCRIPT)],
    expect.objectContaining({
      cwd: '/app', timeoutMs: 1_800_000,
      env: expect.objectContaining({
        KORENET_RUNBOOK_ID: GADGET_BACKEND_REPAIR_ID, KORENET_CORRELATION_ID: cid,
        KORENET_CONFIRMATION_PHRASE: phrase, KORENET_RUNBOOK_PARAMETERS: '{"execute":false}',
        KORENET_APPROVAL_EXPIRES_AT: approval.expiresAt,
        KORENET_APPROVED_AUTHORITY_ID: approval.authorityId,
        KORENET_APPROVED_AUTHORITY_ROLE: approval.authorityRole,
        KORENET_APPROVED_SOURCE_CHANNEL: approval.sourceChannel,
        KORENET_APPROVED_PUBLIC_KEY_SHA256: createHash('sha256').update('test-public-key').digest('hex'),
      }),
    }));
});

test.each(['wrong-runbook', 'wrong-correlation', 'wrong-phrase', 'missing-key'])(
  'refuses mismatched verified context: %s', (fault) => {
    expect(() => dispatchGadgetAuditBackendRepair('/app', cid,
      fault === 'wrong-phrase' ? 'continue' : phrase, {},
      { ...approval, ...(fault === 'wrong-runbook' ? { runbookId: 'other' } : {}),
        ...(fault === 'wrong-correlation' ? { correlationId: 'other' } : {}) },
      fault === 'missing-key' ? '' : 'test-public-key',
    )).toThrow('Verified backend approval context');
    expect(run).not.toHaveBeenCalled();
  });

test('canonical controller and build paths retain the repair payload', () => {
  const root = resolve(__dirname, '../../..');
  const index = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(index).toContain('...gadgetAuditBackendRepairRegistration(),');
  expect(index).toContain('} else if (runbookId === GADGET_BACKEND_REPAIR_ID)');
  expect(index).toContain('parameters, approvalEnvelope, authority.publicKeyPem');
  const docker = readFileSync(join(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const stager = readFileSync(join(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
  for (const file of [GADGET_BACKEND_REPAIR_SCRIPT, 'Scripts/rb_gadget_portal_rollout_001.py',
    'services/korenet-prime/production-config.proposal.yaml',
    'services/korenet-prime/keyvault.proposal.yaml', 'services/omegaprime/eventbus.proposal.yaml']) {
    expect(docker).toContain(file);
    expect(stager).toContain(`"${file}"`);
  }
  expect(docker).toContain(`config/runbooks/${GADGET_BACKEND_REPAIR_ID}.yaml`);
});
