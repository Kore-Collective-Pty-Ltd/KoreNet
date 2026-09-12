import { createHash } from 'node:crypto';
import { assertMigrationApproval, authorizeMigrationStep, koreIdMigrationParameters, KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID } from './koreIdFoundationMigrationRunbook';
import { hashApprovalParameters, type ApprovalEnvelope, type ApprovalVerificationResult } from './approvalEnvelope';
import { hashApprovalEnvelope } from './approvalProvenance';
import { EventEmitter } from 'node:events';
import { PassThrough, Writable } from 'node:stream';
import { spawn } from 'node:child_process';
import { dispatchKoreIdFoundationMigration, resolveKoreIdMigrationRuntime } from './koreIdFoundationMigrationRunbook';
import { checkPnrPreflight } from './pnrPreflight';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

jest.mock('node:child_process', () => ({ spawn: jest.fn() }));
jest.mock('./pnrPreflight', () => ({ checkPnrPreflight: jest.fn(), loadPreflightConfigFromEnv: jest.fn(() => ({})) }));

afterEach(() => jest.restoreAllMocks());

function fixture() {
  const correlationId = '4ae8e79d-cf28-443a-a7c6-180fb259d49d';
  const parameters = koreIdMigrationParameters.parse({
    execute: true, tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    expectedHost: 'approved-test.postgres.database.azure.com', expectedDatabase: 'identity',
    migrationHashes: { '20260910000100_KoreIdDurableEntanglements.sql': 'a'.repeat(64),
      '20260910000200_KoreIdEntanglementOutbox.sql': 'b'.repeat(64) },
    executionIntentObject: { runbookId: KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID,
      requestedAction: 'MIGRATE_KOREID_FOUNDATION', movesMoney: false, financialExecution: false },
  });
  const envelope: ApprovalEnvelope = { version: 1, algorithm: 'RS256', authorityId: 'test-authority', authorityRole: 'operator',
    sourceChannel: 'test', runbookId: KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID, correlationId,
    parametersSha256: hashApprovalParameters(parameters), nonce: 'test-nonce-long-enough',
    issuedAt: new Date().toISOString(), expiresAt: new Date(Date.now() + 120000).toISOString(), signature: 'verified-by-outer-gate' };
  const nonceSha256 = createHash('sha256').update(envelope.nonce).digest('hex');
  const approval = { allowed: true, authorityId: envelope.authorityId, authorityRole: envelope.authorityRole, nonceSha256,
    acceptanceReceipt: { runbookId: envelope.runbookId, correlationId, envelopeSha256: hashApprovalEnvelope(envelope) },
  } as Extract<ApprovalVerificationResult, { allowed: true }>;
  return { correlationId, confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID}`, parameters, envelope, approval };
}

test('requires an approval matching exact parameters and confirmation', () => {
  const context = fixture();
  expect(() => assertMigrationApproval(context)).not.toThrow();
  expect(() => assertMigrationApproval({ ...context, confirmationPhrase: 'yes' })).toThrow();
  expect(() => assertMigrationApproval({ ...context, parameters: { ...context.parameters, expectedDatabase: 'other' } })).toThrow();
  expect(() => assertMigrationApproval(context, Date.now() + 180000)).toThrow();
});

test('every request rechecks PNR and rejects changed child context', async () => {
  const context = fixture();
  const request = { type: 'authorize', correlationId: context.correlationId, parameters: context.parameters };
  const allowed = jest.fn(async () => ({ allowed: true as const, state: 'Armed' as const, killSwitchArmed: false as const, rawStatus: {} }));
  expect(await authorizeMigrationStep(context, request, allowed)).toBe(true);
  expect(await authorizeMigrationStep(context, request, allowed)).toBe(true);
  expect(allowed).toHaveBeenCalledTimes(2);
  await expect(authorizeMigrationStep(context, { ...request, parameters: { ...context.parameters, execute: false } }, allowed)).rejects.toThrow();
  expect(allowed).toHaveBeenCalledTimes(2);
});

test('negative and unreachable preflight never authorize', async () => {
  const context = fixture();
  const request = { type: 'authorize', correlationId: context.correlationId, parameters: context.parameters };
  expect(await authorizeMigrationStep(context, request, async () => ({ allowed: false, reason: 'PNR_KILL_SWITCH_ARMED', detail: 'test' }))).toBe(false);
  await expect(authorizeMigrationStep(context, request, async () => { throw new Error('offline'); })).rejects.toThrow();
});

test('strict plan rejects numeric booleans and extra parameters', () => {
  const { parameters } = fixture();
  expect(koreIdMigrationParameters.safeParse({ ...parameters, execute: 'true' }).success).toBe(false);
  expect(koreIdMigrationParameters.safeParse({ ...parameters, skipSnapshot: true }).success).toBe(false);
  expect(koreIdMigrationParameters.safeParse({ ...parameters, tenantId: 'other' }).success).toBe(false);
});

function subprocess(context: ReturnType<typeof fixture>, mutate: (receipt: Record<string, unknown>) => void = () => {}, handshakeCount = 2) {
  jest.spyOn(process, 'cwd').mockReturnValue(resolve(__dirname, '../../..'));
  const child = Object.assign(new EventEmitter(), {
    stdout: new PassThrough(), stderr: new PassThrough(),
    stdin: new Writable(), kill: jest.fn(),
  });
  let requested = 0;
  child.kill.mockImplementation(() => { setImmediate(() => child.emit('close', 1)); return true; });
  child.stdin = new Writable({ write(_chunk, _encoding, callback) {
    callback();
    setImmediate(() => {
      if (context.parameters.execute && requested < handshakeCount) {
        requested++;
        child.stdout.write(JSON.stringify({ type: 'authorize', parameters: context.parameters, correlationId: context.correlationId }) + '\n');
        return;
      }
      const receipt: Record<string, unknown> = {
        runbookId: KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID,
        tenantId: context.parameters.tenantId, database: context.parameters.expectedDatabase,
        correlationId: context.correlationId, causationId: context.correlationId,
        eventType: 'koreid.foundation.migration', timestampUtc: new Date().toISOString(),
        executed: context.parameters.execute, movesMoney: false,
        status: context.parameters.execute ? 'COMPLETED' : 'PLANNED',
        migrationHashes: context.parameters.migrationHashes,
        ...(context.parameters.execute ? { snapshot: {
          verified: true, database: context.parameters.expectedDatabase, host: context.parameters.expectedHost,
          correlationId: context.correlationId, sha256: 'c'.repeat(64), artifactUri: 'file:///retained/before.dump',
        } } : {}),
      };
      mutate(receipt);
      child.stdout.write(JSON.stringify({ type: 'result', result: receipt }) + '\n');
      setImmediate(() => child.emit('close', 0));
    });
  } });
  (spawn as unknown as jest.Mock).mockReturnValue(child);
  (checkPnrPreflight as jest.Mock).mockResolvedValue({ allowed: true });
  return child;
}

test('dispatch completes only after two fresh preflights and matching receipt', async () => {
  jest.clearAllMocks();
  const context = fixture();
  const child = subprocess(context);
  const result = await dispatchKoreIdFoundationMigration(context);
  expect(result.executed).toBe(true);
  expect(checkPnrPreflight).toHaveBeenCalledTimes(2);
  expect(child.kill).not.toHaveBeenCalled();
});

test('dispatch rejects early completion without both authorization handshakes', async () => {
  const context = fixture();
  const child = subprocess(context, () => {}, 1);
  await expect(dispatchKoreIdFoundationMigration(context)).rejects.toThrow();
  expect(child.kill).toHaveBeenCalled();
});

test.each(['snapshot', 'causationId', 'eventType', 'timestampUtc'])(
  'dispatch rejects completion missing %s evidence', async field => {
    const context = fixture();
    subprocess(context, receipt => { delete receipt[field]; });
    await expect(dispatchKoreIdFoundationMigration(context)).rejects.toThrow();
  },
);

test.each([
  ['verified', false],
  ['host', 'other.postgres.database.azure.com'],
  ['database', 'other'],
  ['correlationId', '00000000-0000-4000-8000-000000000000'],
  ['sha256', 'invalid'],
  ['artifactUri', 'https://example.invalid/before.dump'],
  ['artifactUri', 'file:///retained/other.dump'],
])('dispatch rejects mismatched snapshot %s=%s', async (field, value) => {
  const context = fixture();
  subprocess(context, receipt => {
    (receipt.snapshot as Record<string, unknown>)[field as string] = value;
  });
  await expect(dispatchKoreIdFoundationMigration(context)).rejects.toThrow();
});

test.each([
  ['causationId', 'different-request'],
  ['eventType', 'unrelated.event'],
  ['timestampUtc', 'not-a-date'],
  ['timestampUtc', '2026-09-12T12:00:00'],
])('dispatch rejects invalid receipt %s', async (field, value) => {
  const context = fixture();
  subprocess(context, receipt => { receipt[field] = value; });
  await expect(dispatchKoreIdFoundationMigration(context)).rejects.toThrow();
});

test('dry-run returns a plan without mutation authorization requests', async () => {
  jest.clearAllMocks();
  const context = fixture();
  context.parameters.execute = false;
  context.envelope.parametersSha256 = hashApprovalParameters(context.parameters);
  context.approval.acceptanceReceipt.envelopeSha256 = hashApprovalEnvelope(context.envelope);
  subprocess(context);
  const result = await dispatchKoreIdFoundationMigration(context);
  expect(result.status).toBe('PLANNED');
  expect(result.executed).toBe(false);
  expect(checkPnrPreflight).not.toHaveBeenCalled();
});

test('both executor packaging paths include the runtime and fixed migration files', () => {
  const root = resolve(__dirname, '../../..');
  const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
  for (const path of [
    'Scripts/migrations/koreid_foundation_migration.py',
    'Scripts/migrations/koreid_foundation_runtime.py',
    'Fabric.Data/Migrations/20260910000100_KoreIdDurableEntanglements.sql',
    'Fabric.Data/Migrations/20260910000200_KoreIdEntanglementOutbox.sql',
  ]) {
    expect(dockerfile).toContain(`COPY ${path} ./${path}`);
    expect(stager).toContain(`Copy-RepoPath "${path}"`);
  }
  expect(dockerfile).toContain('postgresql-client-16');
  const registry = readFileSync(resolve(root, 'Tools/runbook-executor/src/index.ts'), 'utf8');
  expect(registry).toContain('envelope: approvalEnvelope, approval: approvalDecision');
  expect(registry).toContain("executionPath: 'executor-python-handshake'");
});

test('runtime resolves from the packaged working directory rather than the source layout', () => {
  const root = resolve('/app');
  const expected = resolve(root, 'Scripts/migrations/koreid_foundation_runtime.py');
  expect(resolveKoreIdMigrationRuntime(root, path => path === expected)).toBe(expected);
  expect(() => resolveKoreIdMigrationRuntime(root, () => false)).toThrow(/runtime/);
});