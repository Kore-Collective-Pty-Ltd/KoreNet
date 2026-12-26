import { createHash } from 'node:crypto';
import { z } from 'zod';
import { DC10_AUTHORITY_CUTOVER_RUNBOOK_ID } from './dc10AuthorityCutoverRunbook';

const domain = z.enum(['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE']);
const hash = z.string().regex(/^[a-f0-9]{64}$/);
const parameters = z.object({
  tenantId: z.string().uuid(), correlationId: z.string().uuid(),
  idempotencyKey: z.string().min(1).max(128),
  domains: z.array(domain).min(1), burnInMinutes: z.number().int().min(30).max(1440),
  backupEvidenceSha256: hash, schemaReadinessEvidenceSha256: hash,
  phase2SeveranceEvidenceId: z.string().min(1), expectedRegistrySha256: hash,
}).strict();
export type Dc10Parameters = z.infer<typeof parameters>;
export type Dc10Phase = 'validate' | 'stage-rollback' | 'freeze' | 'final-sync' | 'reconcile'
  | 'flip' | 'burn-in' | 'rollback-freeze' | 'reverse-sync' | 'restore-authority' | 'resume-postgres';
const evidenceSchema = z.object({
  tenantId: z.string().uuid(), correlationId: z.string().uuid(),
  phase: z.string(), status: z.literal('PASS'),
  domains: z.array(domain).min(1), evidenceSha256: hash,
  details: z.record(z.unknown()),
}).strict();
export type Dc10Evidence = z.infer<typeof evidenceSchema>;
export interface Dc10Controls {
  invoke(phase: Dc10Phase, input: Dc10Parameters, prior: Dc10Evidence[], mode: 'cutover' | 'rollback'): Promise<unknown>;
  audit(event: Record<string, unknown>): Promise<void>;
}

function requireTrue(value: unknown, label: string): void {
  if (value !== true) throw new Error(`DC10 ${label} not verified`);
}

function requireZero(value: unknown, label: string): void {
  if (value !== 0) throw new Error(`DC10 ${label} is not zero`);
}

export async function coordinateDc10Cutover(
  raw: Dc10Parameters, confirmationPhrase: string, controls: Dc10Controls,
  mode: 'cutover' | 'rollback' = 'cutover',
) {
  const input = parameters.parse(raw);
  if (new Set(input.domains).size !== input.domains.length) throw new Error('DC10 duplicate domain');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${DC10_AUTHORITY_CUTOVER_RUNBOOK_ID}`) {
    throw new Error('DC10 confirmation mismatch');
  }
  const evidence: Dc10Evidence[] = [];
  const phases: Dc10Phase[] = mode === 'cutover'
    ? ['validate', 'stage-rollback', 'freeze', 'final-sync', 'reconcile', 'flip', 'burn-in']
    : ['validate', 'rollback-freeze', 'reverse-sync', 'reconcile', 'restore-authority', 'resume-postgres'];
  let attemptedPhase: Dc10Phase = 'validate';
  try {
    for (const phase of phases) {
      attemptedPhase = phase;
      await controls.audit({ eventType: 'DC10_PHASE_REQUESTED', phase, mode,
        correlationId: input.correlationId, tenantId: input.tenantId, timestampUtc: new Date().toISOString() });
      const record = evidenceSchema.parse(await controls.invoke(phase, input, evidence, mode));
      if (record.phase !== phase || record.tenantId !== input.tenantId || record.correlationId !== input.correlationId
        || new Set(record.domains).size !== input.domains.length || record.domains.length !== input.domains.length
        || input.domains.some(item => !record.domains.includes(item))) throw new Error('DC10 evidence binding mismatch');
      const details = record.details;
      if (phase === 'validate') {
        for (const key of ['authorizationVerified', 'pnrAllowed', 'killSwitchClear', 'backupVerified',
          'schemaVerified', 'phase2Verified', 'exclusiveLeaseHeld', 'durableCheckpointVerified']) requireTrue(details[key], key);
      }
      if (phase === 'stage-rollback') requireTrue(details['rollbackVerified'], 'rollback');
      if (phase === 'freeze' || phase === 'rollback-freeze') {
        requireTrue(details['allWritersQuiesced'], 'writer freeze');
        requireZero(details['inFlightMutations'], 'in-flight mutations');
        if (typeof details['settleWindowSeconds'] !== 'number' || details['settleWindowSeconds'] < 60) {
          throw new Error('DC10 settle window not observed');
        }
      }
      if (['final-sync', 'reverse-sync', 'reconcile'].includes(phase)) {
        requireZero(details['driftRows'], 'drift');
        requireZero(details['unresolvedDifferences'], 'differences');
        requireTrue(details['financialReconciliationPassed'], 'financial reconciliation');
      }
      if (phase === 'flip' || phase === 'restore-authority') {
        const expected = phase === 'flip' ? 'SQL:korenet-sql' : 'POSTGRESQL:korenetprog';
        if (details['writerAuthority'] !== expected) throw new Error('DC10 writer authority mismatch');
        requireTrue(details['registryCompareAndSwapVerified'], 'registry compare-and-swap');
      }
      if (phase === 'burn-in') {
        if (typeof details['observedSeconds'] !== 'number' || details['observedSeconds'] < input.burnInMinutes * 60) {
          throw new Error('DC10 burn-in duration not observed');
        }
        requireZero(details['dataLossFindings'], 'data loss');
        requireTrue(details['postgresReadOnly'], 'PostgreSQL read-only');
        requireTrue(details['rollbackVerified'], 'rollback');
      }
      if (phase === 'resume-postgres') requireTrue(details['allWritersResumed'], 'writer resume');
      evidence.push(record);
      await controls.audit({ eventType: 'DC10_PHASE_VERIFIED', phase, mode, evidenceSha256: record.evidenceSha256,
        correlationId: input.correlationId, tenantId: input.tenantId, timestampUtc: new Date().toISOString() });
    }
    return { status: mode === 'cutover' ? 'CUTOVER_VERIFIED' : 'ROLLBACK_VERIFIED', evidence };
  } catch (error) {
    await controls.audit({ eventType: 'DC10_EXECUTION_UNRESOLVED', severity: 'CRITICAL', phase: attemptedPhase, mode,
      correlationId: input.correlationId, tenantId: input.tenantId, timestampUtc: new Date().toISOString(),
      automaticRetry: false, automaticUnfreeze: false });
    throw error;
  }
}

export function dc10HttpsControls(input: {
  endpoint: string;
  authorization: string;
  approvalEnvelope: Record<string, unknown>;
  audit: Dc10Controls['audit'];
  transport?: typeof fetch;
}): Dc10Controls {
  const endpoint = new URL(input.endpoint);
  if (endpoint.protocol !== 'https:' || endpoint.username || endpoint.password || endpoint.search || endpoint.hash) {
    throw new Error('DC10 requires a credential-free HTTPS control endpoint');
  }
  if (!input.authorization || !Object.keys(input.approvalEnvelope).length) throw new Error('DC10 authorization is required');
  const transport = input.transport ?? fetch;
  return {
    audit: input.audit,
    async invoke(phase, parameters, prior, mode) {
      const body = JSON.stringify({ runbookId: DC10_AUTHORITY_CUTOVER_RUNBOOK_ID, phase, mode, parameters,
        priorEvidence: prior, approvalEnvelope: input.approvalEnvelope });
      const response = await transport(endpoint, {
        method: 'POST', redirect: 'error', signal: AbortSignal.timeout(120000),
        headers: { Authorization: input.authorization, 'Content-Type': 'application/json',
          'X-Correlation-ID': parameters.correlationId, 'X-Tenant-ID': parameters.tenantId,
          'Idempotency-Key': createHash('sha256').update(`${parameters.tenantId}:${parameters.idempotencyKey}:${mode}:${phase}`).digest('hex') },
        body,
      });
      if (!response.ok) throw new Error(`DC10 control phase failed with HTTP ${response.status}; outcome requires reconciliation`);
      return response.json();
    },
  };
}
