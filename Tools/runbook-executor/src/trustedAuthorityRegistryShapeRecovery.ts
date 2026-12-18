import { createHash, createPublicKey } from 'node:crypto';
import { z } from 'zod';
import {
  type ApprovalEnvelope, type ApprovalNonceStore, consumeApprovalNonce,
  hashApprovalParameters, loadTrustedAuthoritiesFromEnv, verifyApprovalEnvelope,
} from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import type { ExecutorPersistence } from './executorPersistence';
import { checkPnrPreflight, loadPreflightConfigFromEnv, type PreflightDecision } from './pnrPreflight';

export const REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID = 'RB-TRUSTED-AUTHORITY-REGISTRY-SHAPE-RECOVER-001';
export const REGISTRY_SHAPE_RECOVERY_SECRET = 'KORENET-TRUSTED-AUTHORITY-REGISTRY-JSON';
export const REGISTRY_SHAPE_RECOVERY_VAULT = 'https://koreconfigsa.vault.azure.net';
const sha256 = (value: string) => createHash('sha256').update(value, 'utf8').digest('hex');
const digestSchema = z.string().regex(/^[a-f0-9]{64}$/);
const versionSchema = z.string().regex(/^[a-f0-9]{32}$/);
const authoritySchema = z.object({
  authorityId: z.string().trim().min(1),
  enabled: z.boolean(),
  roles: z.array(z.string().min(1)).nonempty(),
  sourceChannels: z.array(z.string().min(1)).nonempty(),
  algorithms: z.array(z.literal('RS256')).nonempty(),
  publicKeyPem: z.string().min(1),
  automated: z.boolean().optional(),
  checkerOnly: z.boolean().optional(),
}).strict();

export const registryShapeRecoveryRequestSchema = z.object({
  expectedVersion: versionSchema,
  expectedSourceSha256: digestSchema,
  expectedAuthoritySetSha256: digestSchema,
  tenantId: z.string().uuid(),
  causationId: z.string().uuid(),
  idempotencyId: z.string().uuid(),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID),
    requestedAction: z.literal('RECOVER_TRUSTED_AUTHORITY_REGISTRY_ARRAY_SHAPE'),
  }).strict(),
}).strict();

export type RegistryShapeRecoveryRequest = z.infer<typeof registryShapeRecoveryRequestSchema>;
export type RegistrySnapshot = {
  version: string; value: string; enabled: boolean;
  contentType?: string; tags?: Record<string, string>; expiresOn?: Date; notBefore?: Date;
};

export function registryAuthoritySetSha256(registryJson: string): string {
  const authorities = loadTrustedAuthoritiesFromEnv(registryJson);
  const ids = new Set<string>();
  for (const authority of authorities) {
    authoritySchema.parse(authority);
    if (ids.has(authority.authorityId) || authority.publicKeyPem.includes('PRIVATE KEY')) {
      throw new Error('Registry contains duplicate authorities or private key material');
    }
    ids.add(authority.authorityId);
    const key = createPublicKey(authority.publicKeyPem);
    if (key.asymmetricKeyType !== 'rsa') throw new Error('Registry requires RSA public keys');
  }
  return hashApprovalParameters({ authorities });
}

export function planRegistryShapeRecovery(
  parameters: unknown, snapshot: RegistrySnapshot, trustedRegistryJson: string,
) {
  const request = registryShapeRecoveryRequestSchema.parse(parameters);
  if (!snapshot.enabled || snapshot.version !== request.expectedVersion
    || sha256(snapshot.value) !== request.expectedSourceSha256) {
    throw new Error('Registry source version, digest or enabled state differs from attestation');
  }
  if (registryAuthoritySetSha256(trustedRegistryJson) !== request.expectedAuthoritySetSha256) {
    throw new Error('Independent registry snapshot differs from attested authority set');
  }
  const parsed: unknown = JSON.parse(snapshot.value);
  const alreadyArray = Array.isArray(parsed);
  if (!alreadyArray) authoritySchema.parse(parsed);
  const candidateJson = alreadyArray ? snapshot.value : JSON.stringify([parsed]);
  if (registryAuthoritySetSha256(candidateJson) !== request.expectedAuthoritySetSha256) {
    throw new Error('Shape repair would change authorities, roles, channels, algorithms or keys');
  }
  return {
    sourceVersion: snapshot.version,
    sourceSha256: sha256(snapshot.value),
    candidateSha256: sha256(candidateJson),
    authoritySetSha256: request.expectedAuthoritySetSha256,
    requiresWrite: !alreadyArray,
    candidateJson,
  };
}

export interface RegistryRecoveryPort {
  readLatest(): Promise<RegistrySnapshot>;
  readVersion(version: string): Promise<RegistrySnapshot>;
  writeVersion(value: string, properties: RegistrySnapshot): Promise<RegistrySnapshot>;
}

export type RegistryRecoveryEvent = {
  eventType: 'registry.shape.recovery'; correlationId: string; causationId: string;
  timestampUtc: string; severity: 'LOW' | 'HIGH'; source: string;
  topic: 'korenet-vault-errors' | 'korenet-audit-events'; stage: string;
  sourceVersion?: string; writtenVersion?: string; rollbackVersion?: string;
};

export type RegistryRecoveryResult = {
  runbookId: typeof REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID; correlationId: string;
  status: 'PLAN_ONLY' | 'ALREADY_VALID' | 'RECOVERED' | 'ROLLED_BACK' | 'MANUAL_RECONCILIATION_REQUIRED';
  sourceVersion: string; sourceSha256: string; candidateSha256: string; authoritySetSha256: string;
  mutationAttempted: boolean; writtenVersion?: string; rollbackVersion?: string;
};

export type RegistryRecoveryServices = {
  tenantId: string;
  trustedRegistryJson: string;
  independentRegistryJson: string;
  nonceStore: ApprovalNonceStore;
  receiptSigner: ApprovalReceiptSigner;
  persistence: Pick<ExecutorPersistence, 'assertReady' | 'claimOperation' | 'putArtifact'>;
  registry: RegistryRecoveryPort;
  exclusive: <Result>(operation: () => Promise<Result>) => Promise<Result>;
  audit: {
    log(event: RegistryRecoveryEvent): void;
    publish(event: RegistryRecoveryEvent): Promise<void>;
    notify(event: RegistryRecoveryEvent): Promise<void>;
  };
  preflight?: () => Promise<PreflightDecision>;
  env?: NodeJS.ProcessEnv;
  now?: () => Date;
};

function keyFingerprint(publicKeyPem: string): string {
  return createHash('sha256').update(createPublicKey(publicKeyPem)
    .export({ type: 'spki', format: 'der' })).digest('hex');
}

function matchesSnapshot(actual: RegistrySnapshot, expected: RegistrySnapshot): boolean {
  return actual.version === expected.version && actual.value === expected.value
    && actual.enabled === expected.enabled && actual.contentType === expected.contentType
    && actual.expiresOn?.getTime() === expected.expiresOn?.getTime()
    && actual.notBefore?.getTime() === expected.notBefore?.getTime()
    && hashApprovalParameters(actual.tags ?? {}) === hashApprovalParameters(expected.tags ?? {});
}

export async function recoverRegistryArrayShape(input: {
  parameters: unknown; correlationId: string; confirmationPhrase: string;
  approval: ApprovalEnvelope; attestation: ApprovalEnvelope;
}, services: RegistryRecoveryServices): Promise<RegistryRecoveryResult> {
  const correlationId = z.string().uuid().parse(input.correlationId);
  const request = registryShapeRecoveryRequestSchema.parse(input.parameters);
  const env = services.env ?? process.env;
  const now = services.now ?? (() => new Date());
  const preflight = services.preflight ?? (() => checkPnrPreflight({
    ...loadPreflightConfigFromEnv(env), pnrPreflightDisabled: false,
  }));
  let eventSequence = 0;
  const record = async (stage: string, failed = false, details: Partial<RegistryRecoveryEvent> = {}) => {
    const event: RegistryRecoveryEvent = {
      ...details, eventType: 'registry.shape.recovery', correlationId,
      causationId: request.causationId, timestampUtc: now().toISOString(),
      severity: failed ? 'HIGH' : 'LOW', source: REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID,
      topic: failed ? 'korenet-vault-errors' : 'korenet-audit-events', stage,
    };
    const results = await Promise.allSettled([
      services.persistence.putArtifact(request.tenantId, correlationId,
        `registry-shape-event-${++eventSequence}.json`, Buffer.from(JSON.stringify(event))),
      Promise.resolve().then(() => services.audit.log(event)),
      Promise.resolve().then(() => services.audit.publish(event)),
      ...(failed ? [Promise.resolve().then(() => services.audit.notify(event))] : []),
    ]);
    if (results.some(result => result.status === 'rejected')) throw new Error('RECOVERY_AUDIT_UNAVAILABLE');
  };
  const assertArmed = async () => {
    const decision = await preflight();
    if (!decision.allowed || decision.state !== 'Armed' || decision.killSwitchArmed !== false) {
      throw new Error('RECOVERY_PNR_NOT_ARMED');
    }
  };

  try {
    if (request.tenantId !== services.tenantId) throw new Error('RECOVERY_TENANT_MISMATCH');
    if (input.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID}`) {
      throw new Error('RECOVERY_CONFIRMATION_REQUIRED');
    }
    if (request.execute && env['REGISTRY_SHAPE_RECOVERY_ALLOW_WRITE'] !== 'true') {
      throw new Error('RECOVERY_WRITE_DISABLED');
    }
    await services.persistence.assertReady();
    await services.nonceStore.assertReady();
    await assertArmed();
    registryAuthoritySetSha256(services.independentRegistryJson);
    registryAuthoritySetSha256(services.trustedRegistryJson);
    const makers = loadTrustedAuthoritiesFromEnv(services.trustedRegistryJson);
    const attestators = loadTrustedAuthoritiesFromEnv(services.independentRegistryJson);
    const maker = makers.find(authority => authority.authorityId === input.approval.authorityId);
    const attestator = attestators.find(authority => authority.authorityId === input.attestation.authorityId);
    if (!maker || !attestator || maker.authorityId === attestator.authorityId
      || input.approval.nonce === input.attestation.nonce
      || input.attestation.authorityRole !== 'phase0-governance-operator'
      || makers.some(authority => keyFingerprint(authority.publicKeyPem) === keyFingerprint(attestator.publicKeyPem))) {
      throw new Error('RECOVERY_INDEPENDENT_ATTESTATION_REQUIRED');
    }
    const context = { runbookId: REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID, correlationId,
      parameters: request, now: now() };
    const verifiedMaker = await verifyApprovalEnvelope(input.approval, makers,
      services.nonceStore, context, services.receiptSigner, { consumeNonce: false });
    const verifiedAttestator = await verifyApprovalEnvelope(input.attestation, attestators,
      services.nonceStore, context, services.receiptSigner, { consumeNonce: false });
    if (!verifiedMaker.allowed || !verifiedAttestator.allowed) throw new Error('RECOVERY_SIGNATURE_REJECTED');
    for (const verified of [verifiedMaker, verifiedAttestator]) {
      const consumed = await consumeApprovalNonce(services.nonceStore, verified.provenanceClaim);
      if (!consumed.consumed) throw new Error('RECOVERY_APPROVAL_REPLAYED_OR_STORE_UNAVAILABLE');
    }
    return await services.exclusive(async () => {
      const source = await services.registry.readLatest();
      const plan = planRegistryShapeRecovery(request, source, services.trustedRegistryJson);
      const result: RegistryRecoveryResult = { runbookId: REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID,
        correlationId, status: plan.requiresWrite ? 'PLAN_ONLY' : 'ALREADY_VALID',
        sourceVersion: plan.sourceVersion, sourceSha256: plan.sourceSha256,
        candidateSha256: plan.candidateSha256, authoritySetSha256: plan.authoritySetSha256,
        mutationAttempted: false };
      await record(result.status, false, { sourceVersion: source.version });
      if (!request.execute || !plan.requiresWrite) return result;
      if (!await services.persistence.claimOperation({ tenantId: request.tenantId, correlationId,
        runbookId: REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID,
        reference: `${REGISTRY_SHAPE_RECOVERY_VAULT}/secrets/${REGISTRY_SHAPE_RECOVERY_SECRET}/${source.version}`,
        idempotencyId: request.idempotencyId, payloadSha256: hashApprovalParameters(request),
        bindingSha256: plan.authoritySetSha256 })) throw new Error('RECOVERY_VERSION_ALREADY_CLAIMED');
      await services.persistence.putArtifact(request.tenantId, correlationId, 'registry-shape-backup.json',
        Buffer.from(JSON.stringify({ source, plan, makerReceipt: verifiedMaker.acceptanceReceipt,
          independentReceipt: verifiedAttestator.acceptanceReceipt })));
      await assertArmed();
      if (now().getTime() >= Math.min(Date.parse(input.approval.expiresAt), Date.parse(input.attestation.expiresAt))) {
        throw new Error('RECOVERY_APPROVAL_EXPIRED_BEFORE_WRITE');
      }
      if (!matchesSnapshot(await services.registry.readLatest(), source)) throw new Error('RECOVERY_SOURCE_CHANGED');
      await record('WRITE_INTENT', false, { sourceVersion: source.version });
      result.mutationAttempted = true;
      let written: RegistrySnapshot | undefined;
      try {
        written = await services.registry.writeVersion(plan.candidateJson, source);
        versionSchema.parse(written.version);
        if (written.version === source.version) throw new Error('RECOVERY_NEW_VERSION_REQUIRED');
        result.writtenVersion = written.version;
        const expected = { ...source, value: plan.candidateJson, version: written.version };
        if (!matchesSnapshot(written, expected)
          || !matchesSnapshot(await services.registry.readVersion(written.version), expected)
          || !matchesSnapshot(await services.registry.readLatest(), expected)) {
          throw new Error('RECOVERY_POST_WRITE_VERIFICATION_FAILED');
        }
        result.status = 'RECOVERED';
        await record('RECOVERED', false, { sourceVersion: source.version, writtenVersion: written.version });
        return result;
      } catch {
        result.status = 'MANUAL_RECONCILIATION_REQUIRED';
        await record('WRITE_OR_VERIFICATION_FAILED', true,
          { sourceVersion: source.version, writtenVersion: result.writtenVersion });
        if (!written || !versionSchema.safeParse(written.version).success || written.version === source.version) return result;
        try {
          await assertArmed();
          const current = await services.registry.readLatest();
          const saved = await services.registry.readVersion(source.version);
          if (!matchesSnapshot(saved, source) || !matchesSnapshot(current,
            { ...source, value: plan.candidateJson, version: written.version })) {
            throw new Error('RECOVERY_ROLLBACK_CONFLICT');
          }
          await record('ROLLBACK_INTENT', true, { sourceVersion: source.version, writtenVersion: written.version });
          const restored = await services.registry.writeVersion(source.value, source);
          versionSchema.parse(restored.version);
          const expected = { ...source, version: restored.version };
          if (restored.version === written.version || restored.version === source.version
            || !matchesSnapshot(restored, expected)
            || !matchesSnapshot(await services.registry.readVersion(restored.version), expected)
            || !matchesSnapshot(await services.registry.readLatest(), expected)) {
            throw new Error('RECOVERY_ROLLBACK_VERIFICATION_FAILED');
          }
          result.status = 'ROLLED_BACK';
          result.rollbackVersion = restored.version;
          await record('ROLLED_BACK', true, { sourceVersion: source.version,
            writtenVersion: written.version, rollbackVersion: restored.version });
        } catch {
          result.status = 'MANUAL_RECONCILIATION_REQUIRED';
          await record('ROLLBACK_BLOCKED_OR_FAILED', true,
            { sourceVersion: source.version, writtenVersion: written.version });
        }
        return result;
      }
    });
  } catch {
    await record('RECOVERY_REJECTED_OR_INTERRUPTED', true);
    throw new Error('Registry shape recovery rejected or interrupted; inspect correlated audit evidence');
  }
}
