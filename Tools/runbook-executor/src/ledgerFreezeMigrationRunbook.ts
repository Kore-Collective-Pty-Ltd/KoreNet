import { Pool } from 'pg';
import { z } from 'zod';
import type { ApprovalEnvelope, ApprovalVerificationOptions, TrustedAuthority } from './approvalEnvelope';
import { ledgerFreezePoolConfig } from './ledgerFreezePersistence';
import { PersistedLedgerFreezeMigrationEvidence } from './ledgerFreezeMigrationEvidence';
import { loadPreflightConfigFromEnv } from './pnrPreflight';
import { LEDGER_FREEZE_MIGRATION_ID, LedgerFreezeSchemaMigration, ledgerFreezeMigrationSchema,
  type MigrationDependencies } from './ledgerFreezeSchemaMigration';

export function ledgerFreezeOuterApprovalOptions(runbookId: string): ApprovalVerificationOptions | undefined {
  return runbookId === LEDGER_FREEZE_MIGRATION_ID ? { consumeNonce: false } : undefined;
}

export type LedgerFreezeRuntimeDependencies = Pick<MigrationDependencies, 'nonceStore' | 'receiptSigner' | 'reportFailure'> & {
  env: NodeJS.ProcessEnv;
  loadCurrentAuthorities(): Promise<readonly TrustedAuthority[]>;
  onPoolError(error: Error): void;
};

export async function executeLedgerFreezeMigrationRunbook(input: unknown, correlationId: string,
  confirmationPhrase: string, envelope: ApprovalEnvelope, dependencies: LedgerFreezeRuntimeDependencies) {
  const request = ledgerFreezeMigrationSchema.parse(input);
  if (request.correlationId !== correlationId || envelope.correlationId !== correlationId
    || envelope.runbookId !== LEDGER_FREEZE_MIGRATION_ID)
    throw new Error('Migration invocation correlation or runbook mismatch');
  const tenantId = z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
  if (typeof dependencies.loadCurrentAuthorities !== 'function' || typeof dependencies.onPoolError !== 'function'
    || typeof dependencies.reportFailure !== 'function') throw new Error('Migration runtime adapters required');
  const referencesText = dependencies.env.LEDGER_FREEZE_MIGRATION_EVIDENCE_REFERENCES;
  if (!referencesText || Buffer.byteLength(referencesText) > 65536)
    throw new Error('Explicit bounded migration evidence references required');
  const references: unknown = JSON.parse(referencesText);
  const evidence = new PersistedLedgerFreezeMigrationEvidence(tenantId, references, dependencies.loadCurrentAuthorities);
  const config = ledgerFreezePoolConfig({ ...dependencies.env,
    LEDGER_FREEZE_PG_HOST: request.host, LEDGER_FREEZE_PG_DATABASE: request.database });
  const authorities = await dependencies.loadCurrentAuthorities();
  const pool = new Pool(config);
  pool.on('error', dependencies.onPoolError);
  try {
    const migration = new LedgerFreezeSchemaMigration(pool, { tenantId, authorities, evidence,
      nonceStore: dependencies.nonceStore, receiptSigner: dependencies.receiptSigner,
      preflight: loadPreflightConfigFromEnv(dependencies.env), reportFailure: dependencies.reportFailure });
    return await migration.run(request, { confirmationPhrase, envelope });
  } finally { await pool.end(); }
}