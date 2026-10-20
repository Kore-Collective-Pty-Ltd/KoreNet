import { z } from 'zod';
import { hashApprovalParameters, verifyApprovalEnvelope, type ApprovalEnvelope,
  type ApprovalNonceStore, type TrustedAuthority } from '../../../runbook-executor/src/approvalEnvelope';
import type { ApprovalReceiptSigner } from '../../../runbook-executor/src/approvalAcceptanceReceipt';
import { checkPnrPreflight, type PreflightConfig } from '../../../runbook-executor/src/pnrPreflight';
import { bindGovernedExecutorCopyWithDrivers, planExecutorCopyWithDrivers } from './executorPersistenceCopyDrivers';
import { COPY_IDENTITY, CopyBlocked, copyHash, type CopyOutcome, type CopyReview } from './executorPersistenceCopy';

export const EXECUTOR_COPY_RUNBOOK_ID = 'RB-EXECUTOR-HISTORY-SQL-COPY-001';
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const requestSchema = z.object({
  tenantId: z.string().uuid(), correlationId: z.string().uuid(), causationId: z.string().uuid(),
  expectedTargetSchemaSha256: digest,
  maxRowsPerTable: z.number().int().min(1).max(10000).default(1000),
  maxBytes: z.number().int().min(1).max(67108864).default(16777216),
  maxDurationMs: z.number().int().min(1000).max(300000).default(60000),
}).strict();
const reviewSchema = z.object({ signedRequestSha256: digest,
  approvalReference: z.string().min(1).max(512), writerFreezeReviewReference: z.string().min(1).max(512),
  writerFreezeEvidenceSha256: digest }).strict();
const dispatchSchema = z.object({ runbookId: z.literal(EXECUTOR_COPY_RUNBOOK_ID),
  execute: z.boolean().default(false), request: requestSchema, review: reviewSchema.optional(),
  confirmationPhrase: z.string().optional(), approvalEnvelope: z.unknown().optional() }).strict();
const freezeSchema = z.object({
  tenantId: z.string().uuid(), requestParametersSha256: digest, reviewedBy: z.string().min(1),
  validUntilUtc: z.string().datetime(), sourceWritersStopped: z.literal(true), targetWritersStopped: z.literal(true),
  sourceHost: z.literal(COPY_IDENTITY.sourceHost), sourceDatabase: z.literal(COPY_IDENTITY.sourceDatabase),
  targetHost: z.literal(COPY_IDENTITY.targetHost), targetDatabase: z.literal(COPY_IDENTITY.targetDatabase),
  nonceTableEndpoint: z.string().url(), nonceTableName: z.string().min(1),
}).strict();
export type ExecutorCopyDispatcherDependencies = {
  tenantId: string; enabled: boolean; preflight: PreflightConfig;
  nonceTableEndpoint: string; nonceTableName: string; nonceStore: ApprovalNonceStore;
  receiptSigner: ApprovalReceiptSigner;
  loadAuthorities(): Promise<readonly TrustedAuthority[]>;
  loadReviewedArtifact(reference: string): Promise<Buffer>;
  config: Parameters<typeof planExecutorCopyWithDrivers>[0];
  reportAuthorization(event: { tenantId: string; correlationId: string; causationId: string; timestampUtc: string;
    eventType: 'EXECUTOR_HISTORY_COPY_AUTHORIZED'; parametersSha256: string }): Promise<void>;
  reportFailure(event: { tenantId: string; correlationId: string; causationId: string; timestampUtc: string;
    eventType: string; severity: 'HIGH'; code: string }): Promise<void>;
};

export function createExecutorCopyDispatcher(dependencies: ExecutorCopyDispatcherDependencies) {
  const tenantId = z.string().uuid().parse(dependencies.tenantId);
  return {
    runbooks_listRegistered: () => ({ runbooks: [{ runbookId: EXECUTOR_COPY_RUNBOOK_ID,
      registered: true, executable: dependencies.enabled, disabledForExecution: !dependencies.enabled,
      executionPath: 'isolated-migration-dispatcher', defaultExecute: false }] }),
    runbooks_execute: async (input: unknown): Promise<CopyOutcome> => {
      const invocation = dispatchSchema.parse(input);
      const { request } = invocation;
      try {
        if (request.tenantId !== tenantId) throw new CopyBlocked('DISPATCH_TENANT_MISMATCH');
        if (dependencies.preflight.pnrPreflightDisabled || !dependencies.preflight.pnrPreflightUrl)
          throw new CopyBlocked('DISPATCH_PNR_CONFIGURATION');
        if (!invocation.execute) {
          const decision = await checkPnrPreflight(dependencies.preflight);
          if (!decision.allowed) throw new CopyBlocked('DISPATCH_PNR_REJECTED');
          return await planExecutorCopyWithDrivers(dependencies.config, request);
        }
        if (!dependencies.enabled) throw new CopyBlocked('DISPATCH_DISABLED');
        if (invocation.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${EXECUTOR_COPY_RUNBOOK_ID}`)
          throw new CopyBlocked('DISPATCH_CONFIRMATION_REQUIRED');
        const review = reviewSchema.parse(invocation.review);
        const envelope = invocation.approvalEnvelope as ApprovalEnvelope;
        const parameters = { execute: true, request, review };
        const authorize = async (consumeNonce: boolean): Promise<void> => {
          const preflight = await checkPnrPreflight(dependencies.preflight);
          if (!preflight.allowed) throw new CopyBlocked('DISPATCH_PNR_REJECTED');
          await dependencies.nonceStore.assertReady();
          const authorities = await dependencies.loadAuthorities();
          if (!envelope || authorities.filter(authority => authority.authorityId === envelope.authorityId).length !== 1)
            throw new CopyBlocked('DISPATCH_AUTHORITY_MISSING_OR_AMBIGUOUS');
          const artifact = await dependencies.loadReviewedArtifact(review.writerFreezeReviewReference);
          if (artifact.length > 65536 || copyHash(artifact) !== review.writerFreezeEvidenceSha256)
            throw new CopyBlocked('DISPATCH_FREEZE_HASH_MISMATCH');
          const freeze = freezeSchema.parse(JSON.parse(artifact.toString('utf8')));
          const expiry = Date.parse(freeze.validUntilUtc), now = Date.now();
          if (freeze.tenantId !== tenantId || freeze.requestParametersSha256 !== hashApprovalParameters(request)
            || freeze.reviewedBy !== envelope.authorityId || expiry <= now || expiry - now > 3600000
            || freeze.nonceTableEndpoint !== dependencies.nonceTableEndpoint || freeze.nonceTableName !== dependencies.nonceTableName)
            throw new CopyBlocked('DISPATCH_FREEZE_SCOPE_OR_EXPIRY');
          const decision = await verifyApprovalEnvelope(envelope, authorities, dependencies.nonceStore,
            { runbookId: EXECUTOR_COPY_RUNBOOK_ID, correlationId: request.correlationId, parameters },
            dependencies.receiptSigner, { consumeNonce });
          if (!decision.allowed) throw new CopyBlocked(decision.reason);
          if (consumeNonce) await dependencies.reportAuthorization({ tenantId, correlationId: request.correlationId,
            causationId: request.causationId, timestampUtc: new Date().toISOString(),
            eventType: 'EXECUTOR_HISTORY_COPY_AUTHORIZED', parametersSha256: hashApprovalParameters(parameters) });
        };
        const execute = bindGovernedExecutorCopyWithDrivers({ config: dependencies.config,
          authorize: () => authorize(true), authorizeCommit: () => authorize(false) });
        return await execute(undefined, request, review as CopyReview);
      } catch (error) {
        const code = error instanceof CopyBlocked ? error.code : 'DISPATCH_VALIDATION_OR_RUNTIME_FAILURE';
        await dependencies.reportFailure({ tenantId, correlationId: request.correlationId, causationId: request.causationId,
          timestampUtc: new Date().toISOString(), eventType: 'EXECUTOR_HISTORY_COPY_REJECTED', severity: 'HIGH', code });
        throw new CopyBlocked(code);
      }
    },
  };
}