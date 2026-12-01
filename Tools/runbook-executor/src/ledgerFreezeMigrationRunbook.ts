import { Pool, type PoolClient } from './sqlFacade';
import { z } from 'zod';
import { hashApprovalParameters, verifyApprovalEnvelope,
  type ApprovalEnvelope, type ApprovalVerificationOptions, type TrustedAuthority } from './approvalEnvelope';
import { ledgerFreezePoolConfig } from './ledgerFreezePersistence';
import { PersistedLedgerFreezeMigrationEvidence } from './ledgerFreezeMigrationEvidence';
import { loadPreflightConfigFromEnv } from './pnrPreflight';
import { LEDGER_FREEZE_MIGRATION_ID, LedgerFreezeSchemaMigration, ledgerFreezeMigrationSchema,
  type MigrationDependencies } from './ledgerFreezeSchemaMigration';
export { LEDGER_FREEZE_MIGRATION_ID } from './ledgerFreezeSchemaMigration';

export const LEDGER_FREEZE_RECOVERY_ID = 'RB-LEDGER-FREEZE-RECOVERY-001';
export const ledgerFreezeRecoverySchema = z.object({
  tenantId: z.string().uuid(), correlationId: z.string().uuid(),
  request: ledgerFreezeMigrationSchema.refine(request => request.execute, 'Original execution request required'),
  retryAuditDelivery: z.boolean().default(false),
}).strict();
export type LedgerFreezeAuditEvent = {
  eventId: string; tenantId: string; correlationId: string; causationId: string;
  eventType: string; timestampUtc: string; payload: Record<string, unknown>;
};
type AuditDelivery = (destination: 'EVENTBUS' | 'TEAMS', event: LedgerFreezeAuditEvent) => Promise<void>;

export async function recoverLedgerFreezeMigration(input: unknown, envelope: ApprovalEnvelope,
  dependencies: LedgerFreezeRuntimeDependencies & { deliverAudit: AuditDelivery }) {
  const recovery = ledgerFreezeRecoverySchema.parse(input);
  const tenantId = z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
  if (recovery.tenantId !== tenantId) throw new Error('Migration recovery tenant mismatch');
  const authorities = await dependencies.loadCurrentAuthorities();
  if (!Array.isArray(authorities) || authorities.filter(authority => authority.authorityId === envelope.authorityId).length !== 1)
    throw new Error('Recovery authority missing or ambiguous');
  const decision = await verifyApprovalEnvelope(envelope, authorities, dependencies.nonceStore,
    { runbookId: LEDGER_FREEZE_RECOVERY_ID, correlationId: recovery.correlationId, parameters: recovery },
    dependencies.receiptSigner, { consumeNonce: false });
  if (!decision.allowed) throw new Error('Migration recovery authorization refused');
  const pool = new Pool(ledgerFreezePoolConfig({ ...dependencies.env,
    LEDGER_FREEZE_SQL_SERVER: recovery.request.host, LEDGER_FREEZE_SQL_DATABASE: recovery.request.database }));
  pool.on('error', dependencies.onPoolError);
  try {
    const referencesText = dependencies.env.LEDGER_FREEZE_MIGRATION_EVIDENCE_REFERENCES;
    if (!referencesText || Buffer.byteLength(referencesText) > 65536) throw new Error('Explicit bounded migration evidence references required');
    const evidence = new PersistedLedgerFreezeMigrationEvidence(tenantId, JSON.parse(referencesText), dependencies.loadCurrentAuthorities);
    const migration = new LedgerFreezeSchemaMigration(pool, { tenantId, evidence,
      loadCurrentAuthorities: dependencies.loadCurrentAuthorities, nonceStore: dependencies.nonceStore,
      receiptSigner: dependencies.receiptSigner, preflight: loadPreflightConfigFromEnv(dependencies.env),
      reportFailure: dependencies.reportFailure });
    const result = await migration.reconcile({ request: recovery.request, correlationId: recovery.correlationId }, async scope => {
      if (scope.tenantId !== tenantId || scope.parametersSha256 !== hashApprovalParameters(recovery.request))
        throw new Error('Recovery read scope changed');
    });
    if (result.status !== 'COMMITTED_VISIBLE' || !recovery.retryAuditDelivery) return { ...result, auditRetried: false };
    await deliverMigrationAudit(pool, recovery, dependencies.deliverAudit);
    return { ...result, auditRetried: true };
  } finally { await pool.end(); }
}

export async function deliverMigrationAudit(pool: Pool, scope: z.infer<typeof ledgerFreezeRecoverySchema>, deliver: AuditDelivery) {
  let client: PoolClient | undefined;
  let committing = false;
  let discard = false;
  try {
    client = await pool.connect();
    await client.query('BEGIN ISOLATION LEVEL READ COMMITTED');
    await client.query('SET LOCK_TIMEOUT 10000');
    const identity = await client.query(`SELECT DB_NAME() AS [database],
      CONVERT(nvarchar(256), SERVERPROPERTY('ServerName')) AS [server],
      (SELECT CASE WHEN encrypt_option = 'TRUE' THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
    if (identity.rows[0]?.database !== scope.request.database || identity.rows[0]?.server !== 'korenet-sql-san-prod'
      || identity.rows[0]?.tls !== true) throw new Error('Audit database identity mismatch');
    const result = await client.query(`SELECT TOP 2 event.* FROM ledger_freeze.outbox event WITH (UPDLOCK)
      WHERE tenant_id=$1 AND correlation_id=$2 AND event_type='ledger.freeze.schema.migrated'
        AND JSON_VALUE(event.payload,'$.parametersSha256')=$3 ORDER BY event_id`,
    [scope.tenantId, scope.request.correlationId, hashApprovalParameters(scope.request)]);
    if (result.rows.length !== 1) throw new Error('Migration audit missing or ambiguous');
    const row = result.rows[0];
    const event: LedgerFreezeAuditEvent = {
      eventId: z.string().uuid().parse(row.event_id), tenantId: z.string().uuid().parse(row.tenant_id),
      correlationId: z.string().uuid().parse(row.correlation_id), causationId: z.string().uuid().parse(row.causation_id),
      eventType: z.literal('ledger.freeze.schema.migrated').parse(row.event_type),
      timestampUtc: z.coerce.date().parse(row.timestamp_utc).toISOString(),
      payload: z.object({ migrationSha256: z.string(), afterSchemaSha256: z.string(), parametersSha256: z.string() }).parse(row.payload),
    };
    if (event.tenantId !== scope.tenantId || event.correlationId !== scope.request.correlationId
      || event.payload.parametersSha256 !== hashApprovalParameters(scope.request)
      || event.payload.migrationSha256 !== scope.request.migrationSha256) throw new Error('Migration audit scope conflict');
    for (const destination of ['EVENTBUS', 'TEAMS'] as const) {
      const done = await client.query('SELECT 1 FROM ledger_freeze.outbox_delivery WHERE event_id=$1 AND destination=$2',
        [event.eventId, destination]);
      if (done.rows.length) continue;
      await deliver(destination, event);
      await client.query(`INSERT INTO ledger_freeze.outbox_delivery(event_id,destination) SELECT $1,$2
        WHERE NOT EXISTS (SELECT 1 FROM ledger_freeze.outbox_delivery WHERE event_id=$1 AND destination=$2)`,
        [event.eventId, destination]);
    }
    committing = true;
    await client.query('COMMIT');
  } catch {
    discard = committing;
    if (client && !committing) { try { await client.query('ROLLBACK'); } catch { discard = true; } }
    throw new Error('Migration audit delivery incomplete; retry delivery only with stable event ID');
  } finally { client?.release(discard ? true : undefined); }
}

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
    LEDGER_FREEZE_SQL_SERVER: request.host, LEDGER_FREEZE_SQL_DATABASE: request.database });
  const pool = new Pool(config);
  pool.on('error', dependencies.onPoolError);
  try {
    const migration = new LedgerFreezeSchemaMigration(pool, { tenantId, evidence,
      loadCurrentAuthorities: dependencies.loadCurrentAuthorities,
      nonceStore: dependencies.nonceStore, receiptSigner: dependencies.receiptSigner,
      preflight: loadPreflightConfigFromEnv(dependencies.env), reportFailure: dependencies.reportFailure });
    return await migration.run(request, { confirmationPhrase, envelope });
  } finally { await pool.end(); }
}
