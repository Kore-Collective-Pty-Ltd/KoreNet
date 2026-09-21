import { Pool } from 'pg';
import { z } from 'zod';
import { hashApprovalParameters, verifyApprovalEnvelope,
  type ApprovalEnvelope, type ApprovalVerificationOptions, type TrustedAuthority } from './approvalEnvelope';
import { ledgerFreezePoolConfig } from './ledgerFreezePersistence';
import { loadPreflightConfigFromEnv } from './pnrPreflight';
import { FABRIC_AMOUNT_MIGRATION_ID, FabricAmountMigration, fabricAmountMigrationSchema,
  type FabricAmountMigrationDependencies } from './fabricAmountMigration';
export { FABRIC_AMOUNT_MIGRATION_ID } from './fabricAmountMigration';

export const FABRIC_AMOUNT_RECOVERY_ID = 'RB-FABRICDB-AMOUNT-RECOVERY-001';
export const fabricAmountRecoverySchema = z.object({
  tenantId: z.string().uuid(), correlationId: z.string().uuid(),
  request: fabricAmountMigrationSchema.refine(request => request.execute, 'Original execution request required'),
}).strict();

export type FabricAmountRuntimeDependencies =
  Pick<FabricAmountMigrationDependencies, 'nonceStore' | 'receiptSigner' | 'reportFailure'> & {
    env: NodeJS.ProcessEnv;
    loadCurrentAuthorities(): Promise<readonly TrustedAuthority[]>;
    onPoolError(error: Error): void;
  };

// The inner migration spends the nonce inside its own locked transaction, so the outer
// dispatch gate must verify the same envelope without consuming it first.
export function fabricAmountOuterApprovalOptions(runbookId: string): ApprovalVerificationOptions | undefined {
  return runbookId === FABRIC_AMOUNT_MIGRATION_ID ? { consumeNonce: false } : undefined;
}

function migrationPool(request: z.infer<typeof fabricAmountMigrationSchema>,
  dependencies: FabricAmountRuntimeDependencies) {
  const pool = new Pool(ledgerFreezePoolConfig({ ...dependencies.env,
    LEDGER_FREEZE_PG_HOST: request.host, LEDGER_FREEZE_PG_DATABASE: request.database }));
  pool.on('error', dependencies.onPoolError);
  return pool;
}

function buildMigration(pool: Pool, tenantId: string, dependencies: FabricAmountRuntimeDependencies) {
  return new FabricAmountMigration(pool, { tenantId,
    loadCurrentAuthorities: dependencies.loadCurrentAuthorities, nonceStore: dependencies.nonceStore,
    receiptSigner: dependencies.receiptSigner, preflight: loadPreflightConfigFromEnv(dependencies.env),
    reportFailure: dependencies.reportFailure });
}

export async function executeFabricAmountMigrationRunbook(input: unknown, correlationId: string,
  confirmationPhrase: string, envelope: ApprovalEnvelope, dependencies: FabricAmountRuntimeDependencies) {
  const request = fabricAmountMigrationSchema.parse(input);
  if (request.correlationId !== correlationId || envelope.correlationId !== correlationId
    || envelope.runbookId !== FABRIC_AMOUNT_MIGRATION_ID)
    throw new Error('Migration invocation correlation or runbook mismatch');
  const tenantId = z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
  const pool = migrationPool(request, dependencies);
  try {
    return await buildMigration(pool, tenantId, dependencies).run(request, { confirmationPhrase, envelope });
  } finally { await pool.end(); }
}

export async function recoverFabricAmountMigration(input: unknown, envelope: ApprovalEnvelope,
  dependencies: FabricAmountRuntimeDependencies) {
  const recovery = fabricAmountRecoverySchema.parse(input);
  const tenantId = z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
  if (recovery.tenantId !== tenantId) throw new Error('Migration recovery tenant mismatch');
  const authorities = await dependencies.loadCurrentAuthorities();
  if (!Array.isArray(authorities) || authorities.filter(authority => authority.authorityId === envelope.authorityId).length !== 1)
    throw new Error('Recovery authority missing or ambiguous');
  const decision = await verifyApprovalEnvelope(envelope, authorities, dependencies.nonceStore,
    { runbookId: FABRIC_AMOUNT_RECOVERY_ID, correlationId: recovery.correlationId, parameters: recovery },
    dependencies.receiptSigner, { consumeNonce: false });
  if (!decision.allowed) throw new Error('Migration recovery authorization refused');
  const pool = migrationPool(recovery.request, dependencies);
  try {
    return await buildMigration(pool, tenantId, dependencies)
      .reconcile({ request: recovery.request, correlationId: recovery.correlationId }, async scope => {
        if (scope.tenantId !== tenantId || scope.parametersSha256 !== hashApprovalParameters(recovery.request))
          throw new Error('Recovery read scope changed');
      });
  } finally { await pool.end(); }
}
