import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { z } from 'zod';
import { type ApprovalEnvelope, type ApprovalVerificationResult, hashApprovalParameters } from './approvalEnvelope';
import { hashApprovalEnvelope } from './approvalProvenance';
import { checkPnrPreflight, loadPreflightConfigFromEnv } from './pnrPreflight';

export const KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID = 'RB-KOREID-FOUNDATION-MIGRATE-001';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
export const koreIdMigrationParameters = z.object({
  execute: z.boolean().default(false),
  tenantId: z.literal(tenantId),
  expectedHost: z.string().regex(/^[a-z0-9][a-z0-9-]*\.postgres\.database\.azure\.com$/),
  expectedDatabase: z.string().regex(/^[A-Za-z][A-Za-z0-9_]{0,62}$/),
  migrationHashes: z.object({
    '20260910000100_KoreIdDurableEntanglements.sql': z.string().regex(/^[a-f0-9]{64}$/),
    '20260910000200_KoreIdEntanglementOutbox.sql': z.string().regex(/^[a-f0-9]{64}$/),
  }).strict(),
  executionIntentObject: z.object({
    runbookId: z.literal(KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID),
    requestedAction: z.literal('MIGRATE_KOREID_FOUNDATION'),
    movesMoney: z.literal(false), financialExecution: z.literal(false),
  }).strict(),
}).strict();

type AcceptedApproval = Extract<ApprovalVerificationResult, { allowed: true }>;
type Context = {
  correlationId: string; confirmationPhrase: string; parameters: Record<string, unknown>;
  envelope: ApprovalEnvelope; approval: AcceptedApproval;
};

export function assertMigrationApproval(context: Context, now = Date.now()): void {
  z.string().uuid().parse(context.correlationId);
  koreIdMigrationParameters.parse(context.parameters);
  const { envelope, approval } = context;
  if (context.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID}` ||
      envelope.runbookId !== KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID || envelope.correlationId !== context.correlationId ||
      envelope.parametersSha256 !== hashApprovalParameters(context.parameters) ||
      !Number.isFinite(Date.parse(envelope.expiresAt)) || Date.parse(envelope.expiresAt) <= now ||
      approval.allowed !== true || approval.authorityId !== envelope.authorityId ||
      approval.acceptanceReceipt.runbookId !== envelope.runbookId ||
      approval.acceptanceReceipt.correlationId !== context.correlationId ||
      approval.acceptanceReceipt.envelopeSha256 !== hashApprovalEnvelope(envelope) ||
      approval.nonceSha256 !== createHash('sha256').update(envelope.nonce).digest('hex')) {
    throw new Error('KoreID migration requires the matching accepted executor approval');
  }
}

export async function authorizeMigrationStep(
  context: Context, request: unknown,
  preflight = () => checkPnrPreflight({ ...loadPreflightConfigFromEnv(), pnrPreflightDisabled: false }),
): Promise<boolean> {
  assertMigrationApproval(context);
  const message = z.object({ type: z.literal('authorize'), correlationId: z.string().uuid(),
    parameters: koreIdMigrationParameters }).strict().parse(request);
  if (message.correlationId !== context.correlationId ||
      hashApprovalParameters(message.parameters) !== hashApprovalParameters(koreIdMigrationParameters.parse(context.parameters))) {
    throw new Error('Migration subprocess changed the approved context');
  }
  const decision = await preflight();
  assertMigrationApproval(context);
  return decision.allowed === true;
}

export function resolveKoreIdMigrationRuntime(
  root = process.env['REPO_ROOT'] ?? process.cwd(), exists: (path: string) => boolean = existsSync,
): string {
  const script = resolve(root, 'Scripts/migrations/koreid_foundation_runtime.py');
  if (!exists(script)) throw new Error('Packaged KoreID migration runtime is missing');
  return script;
}

export async function dispatchKoreIdFoundationMigration(context: Context): Promise<Record<string, unknown>> {
  assertMigrationApproval(context);
  const plan = koreIdMigrationParameters.parse(context.parameters);
  const script = resolveKoreIdMigrationRuntime();
  return new Promise((resolveResult, reject) => {
    const child = spawn('python3', [script], {
      stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true,
      env: { ...process.env, PYTHONUNBUFFERED: '1' },
    });
    let result: Record<string, unknown> | undefined;
    let authorizations = 0;
    let bytes = 0;
    let failed = false;
    const fail = (message: string) => {
      if (failed) return;
      failed = true;
      child.kill('SIGKILL');
      reject(new Error(message));
    };
    const timer = setTimeout(() => fail('KoreID migration timed out; inspect retained evidence before retrying'), 240_000);
    child.on('error', () => fail('KoreID migration process could not start'));
    child.stdin.on('error', () => fail('KoreID migration authorization channel failed'));
    child.stderr.on('data', (data: Buffer) => {
      bytes += data.length;
      if (bytes > 1024 * 1024) fail('KoreID migration output limit exceeded');
    });
    let pending = Promise.resolve();
    const lines = createInterface({ input: child.stdout });
    lines.on('line', line => {
      bytes += Buffer.byteLength(line);
      if (bytes > 1024 * 1024) { fail('KoreID migration output limit exceeded'); return; }
      pending = pending.then(async () => {
        if (failed) return;
        const message: unknown = JSON.parse(line);
        const base = z.object({ type: z.enum(['authorize', 'result', 'error']) }).passthrough().parse(message);
        if (base.type === 'authorize') {
          if (!plan.execute || result || authorizations >= 2) throw new Error('Unexpected authorization request');
          const allowed = await authorizeMigrationStep(context, message);
          if (!allowed) throw new Error('Immediate PNR preflight denied KoreID migration');
          authorizations++;
          child.stdin.write('{"allowed":true}\n');
        } else if (base.type === 'result') {
          if (result) throw new Error('Duplicate migration result');
          const received = z.object({ type: z.literal('result'), result: z.record(z.unknown()) }).strict().parse(message).result;
            z.string().datetime({ offset: true }).parse(received['timestampUtc']);
          if (received['runbookId'] !== KOREID_FOUNDATION_MIGRATE_RUNBOOK_ID ||
              received['correlationId'] !== context.correlationId || received['tenantId'] !== tenantId ||
              received['causationId'] !== context.correlationId || received['eventType'] !== 'koreid.foundation.migration' ||
              received['database'] !== plan.expectedDatabase || received['executed'] !== plan.execute ||
              received['movesMoney'] !== false || received['status'] !== (plan.execute ? 'COMPLETED' : 'PLANNED') ||
              hashApprovalParameters(z.record(z.unknown()).parse(received['migrationHashes'])) !== hashApprovalParameters(plan.migrationHashes)) {
            throw new Error('Migration receipt does not match the approved request');
          }
          if (plan.execute) {
            const snapshot = z.object({
              verified: z.literal(true), host: z.literal(plan.expectedHost), database: z.literal(plan.expectedDatabase),
              correlationId: z.literal(context.correlationId), sha256: z.string().regex(/^[a-f0-9]{64}$/),
              artifactUri: z.string().url().refine(uri => uri.startsWith('file:///'), 'Expected a retained local snapshot archive'),
            }).passthrough().parse(received['snapshot']);
            if (!snapshot.artifactUri.endsWith('/before.dump')) throw new Error('Unexpected snapshot archive');
          }
          result = received;
        } else {
          throw new Error('KoreID migration failed; raw subprocess diagnostics withheld');
        }
      }).catch(() => fail('KoreID migration protocol or preflight failed; inspect retained evidence'));
    });
    child.on('close', code => {
      clearTimeout(timer);
      void pending.then(() => {
        if (failed) return;
        if (code !== 0 || !result || (plan.execute && authorizations !== 2)) {
          fail('KoreID migration did not return a verified completion receipt');
          return;
        }
        resolveResult(result);
      });
    });
    child.stdin.write(JSON.stringify({ parameters: plan, correlationId: context.correlationId }) + '\n');
  });
}