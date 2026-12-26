import { createHash, randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { TextDecoder } from 'node:util';
import type { Pool, PoolClient } from './sqlFacade';
import { z } from 'zod';
import { verifyApprovalEnvelope, hashApprovalParameters, type ApprovalEnvelope,
  type TrustedAuthority, type ApprovalNonceStore } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { checkPnrPreflight, type PreflightConfig } from './pnrPreflight';
import { fingerprintLedgerFreezeSchema } from './ledgerFreezeSchemaFingerprint';

export const LEDGER_FREEZE_MIGRATION_ID = 'RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001';
export const LEDGER_FREEZE_MIGRATION_SHA256 = '4963191ae5ffc96732031273f267080154fd9ba365dcc9a2254fa0fde32746fb';
const artifactPath = 'Tools/runbook-executor/ledger-freeze.sql';
const digest = z.string().regex(/^[a-f0-9]{64}$/);
export const ledgerFreezeMigrationSchema = z.object({
  host: z.literal('korenet-sql-san-prod.database.windows.net'),
  database: z.literal('KoreNetProd'),
  migrationPath: z.literal(artifactPath), migrationSha256: digest,
  sourceCommit: z.string().regex(/^[a-f0-9]{40}$/), expectedSchemaSha256: digest,
  recoveryEvidenceSha256: digest, azureAcceptanceEvidenceSha256: digest,
  roleReviewEvidenceSha256: digest, quiescenceEvidenceSha256: digest,
  correlationId: z.string().uuid(), idempotencyKey: z.string().min(1).max(128).regex(/^\S+$/),
  execute: z.boolean(),
}).strict();
export type LedgerFreezeMigrationRequest = z.infer<typeof ledgerFreezeMigrationSchema>;
export interface LedgerFreezeMigrationEvidence {
  inspectPrerequisites?(request: LedgerFreezeMigrationRequest, artifact: Buffer, client: PoolClient): Promise<{
    verified: boolean; checks: Array<{ kind: string; verified: boolean; blocker: string | null }>;
    blockers: string[]; executionAuthorized: false;
  }>;
  verifyPrerequisites(request: LedgerFreezeMigrationRequest, artifact: Buffer, client: PoolClient): Promise<void>;
  verifyInstalled(request: LedgerFreezeMigrationRequest, client: PoolClient): Promise<void>;
}
type ApprovalState = 'NOT_ACCEPTED' | 'ACCEPTED' | 'UNKNOWN';
export type MigrationDependencies = {
  tenantId: string;
  loadCurrentAuthorities(): Promise<readonly TrustedAuthority[]>;
  nonceStore: ApprovalNonceStore;
  receiptSigner: ApprovalReceiptSigner;
  preflight: PreflightConfig;
  evidence: LedgerFreezeMigrationEvidence;
  reportFailure(event: { correlationId: string; tenantId: string; timestampUtc: string;
    source: string; severity: 'CRITICAL'; eventType: string;
    outcome: 'NOT_STARTED' | 'ROLLED_BACK' | 'UNKNOWN'; approvalState: ApprovalState }): Promise<void>;
};
const hash = (value: Buffer | string) => createHash('sha256').update(value).digest('hex');

export function ledgerFreezeMigrationBody(bytes: Buffer, expectedSha256: string): string {
  digest.parse(expectedSha256);
  if (expectedSha256 !== LEDGER_FREEZE_MIGRATION_SHA256
    || bytes.length > 1024 * 1024 || hash(bytes) !== LEDGER_FREEZE_MIGRATION_SHA256)
    throw new Error('Migration artifact must match the independently pinned version and request digest');
  const text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes).replace(/\r\n/g, '\n').trim();
  if (!text.startsWith('BEGIN TRANSACTION;\n') || !text.endsWith('\nCOMMIT TRANSACTION;'))
    throw new Error('Unexpected reviewed transaction wrapper');
  return text.slice('BEGIN TRANSACTION;\n'.length, -'\nCOMMIT TRANSACTION;'.length);
}

export function ledgerFreezeMigrationStatements(bytes: Buffer, expectedSha256: string): readonly string[] {
  return [
    ledgerFreezeMigrationBody(bytes, expectedSha256),
    `IF OBJECT_ID(N'ledger_freeze.migration_receipts', N'U') IS NULL
    CREATE TABLE ledger_freeze.migration_receipts (
        migration_id NVARCHAR(200) NOT NULL CONSTRAINT pk_lf_migration_receipts PRIMARY KEY,
        parameters_sha256 CHAR(64) NOT NULL, receipt NVARCHAR(MAX) NOT NULL CHECK (ISJSON(receipt) = 1))`,
    'REVOKE ALL ON OBJECT::ledger_freeze.migration_receipts FROM public',
    `IF OBJECT_ID(N'ledger_freeze.migration_receipts_immutable', N'TR') IS NULL
        EXEC(N'CREATE TRIGGER ledger_freeze.migration_receipts_immutable
        ON ledger_freeze.migration_receipts AFTER UPDATE, DELETE AS
        BEGIN SET NOCOUNT ON; THROW 55000, ''Immutable ledger control history'', 1; END')`,
  ];
}

export class LedgerFreezeSchemaMigration {
  constructor(private readonly pool: Pool, private readonly dependencies: MigrationDependencies) {
    if (!dependencies) throw new Error('Verified migration adapters are required');
    z.string().uuid().parse(dependencies.tenantId);
    const callbacks = [pool?.connect, dependencies.evidence?.verifyPrerequisites,
      dependencies.evidence?.verifyInstalled,
      dependencies.reportFailure, dependencies.nonceStore?.consume, dependencies.nonceStore?.query,
      dependencies.nonceStore?.assertReady, dependencies.receiptSigner?.signPayload, dependencies.loadCurrentAuthorities];
    if (callbacks.some(callback => typeof callback !== 'function')) throw new Error('Verified migration adapters are required');
    if (!dependencies.preflight
      || typeof dependencies.receiptSigner.keyId !== 'string' || !dependencies.receiptSigner.keyId.trim())
      throw new Error('Migration approval and preflight configuration is required');
  }

  private async currentAuthorities(authorityId: string): Promise<readonly TrustedAuthority[]> {
    const authorities = await this.dependencies.loadCurrentAuthorities();
    if (!Array.isArray(authorities)) throw new Error('Current authority registry unavailable');
    const matches = authorities.filter(authority => authority.authorityId === authorityId);
    if (matches.length !== 1 || !matches[0]?.enabled) throw new Error('Current execution authority unavailable or revoked');
    return authorities;
  }

  async reconcile(input: unknown, authorizeRead: (scope: {
    tenantId: string; correlationId: string; migrationCorrelationId: string;
    runbookId: string; host: string; database: string; parametersSha256: string;
  }) => Promise<void>) {
    const reconciliation = z.object({ correlationId: z.string().uuid(),
      request: ledgerFreezeMigrationSchema.refine(request => request.execute, 'Original execute request required'),
    }).strict().parse(input);
    const request = reconciliation.request;
    const parametersSha256 = hashApprovalParameters(request);
    let client: PoolClient | undefined;
    let began = false;
    let discard = false;
    try {
      if (typeof authorizeRead !== 'function') throw new Error('Migration reconciliation authorization required');
      await authorizeRead({ tenantId: this.dependencies.tenantId, correlationId: reconciliation.correlationId,
        migrationCorrelationId: request.correlationId, runbookId: LEDGER_FREEZE_MIGRATION_ID,
        host: request.host, database: request.database, parametersSha256 });
      client = await this.pool.connect();
      await client.query('BEGIN TRANSACTION READ ONLY');
      began = true;
      await client.query('SET LOCK_TIMEOUT 10000');
      const identity = await client.query(`SELECT DB_NAME() AS database,
        CONVERT(nvarchar(128), SERVERPROPERTY('ServerName')) AS server,
        (SELECT CASE WHEN encrypt_option = 'TRUE' THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
      const target = identity.rows[0];
      if (target?.database !== request.database || target?.server !== 'korenet-sql-san-prod' || target?.tls !== true)
        throw new Error('Approved Azure migration identity or TLS mismatch');
      await client.query(`DECLARE @lock int; EXEC @lock = sp_getapplock @Resource='ledger_freeze_migration',
        @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=10000;
        IF @lock < 0 THROW 55000, 'Migration application lock acquisition failed', 1;`);
      const existing = await client.query(`SELECT CASE WHEN OBJECT_ID(N'ledger_freeze.migration_receipts', 'U') IS NOT NULL
        THEN N'ledger_freeze.migration_receipts' ELSE NULL END AS receipt_table`);
      if (!existing.rows[0]?.receipt_table) {
        await client.query('ROLLBACK'); began = false;
        return { status: 'UNKNOWN' as const, reason: 'No migration receipt is visible; do not infer rollback or retry execution' };
      }
      const rows = await client.query('SELECT parameters_sha256, receipt FROM ledger_freeze.migration_receipts WHERE migration_id=@p1',
        [LEDGER_FREEZE_MIGRATION_ID]);
      if (rows.rows.length !== 1) throw new Error('Migration receipt missing or ambiguous');
      const saved = rows.rows[0];
      const receipt = z.object({ runbookId: z.literal(LEDGER_FREEZE_MIGRATION_ID),
        tenantId: z.string().uuid(), correlationId: z.string().uuid(), host: z.string(), database: z.string(),
        migrationSha256: digest, sourceCommit: z.string().regex(/^[a-f0-9]{40}$/), parametersSha256: digest,
        beforeSchemaSha256: digest, afterSchemaSha256: digest,
      }).passthrough().parse(saved.receipt);
      if (saved.parameters_sha256 !== parametersSha256 || receipt.parametersSha256 !== parametersSha256
        || receipt.tenantId !== this.dependencies.tenantId || receipt.correlationId !== request.correlationId
        || receipt.host !== request.host || receipt.database !== request.database
        || receipt.migrationSha256 !== request.migrationSha256 || receipt.sourceCommit !== request.sourceCommit
        || receipt.beforeSchemaSha256 !== request.expectedSchemaSha256)
        throw new Error('Migration receipt scope or parameter conflict');
      if (await fingerprintLedgerFreezeSchema(client) !== receipt.afterSchemaSha256)
        throw new Error('Installed schema differs from recorded migration outcome');
      await client.query('ROLLBACK'); began = false;
      return { status: 'COMMITTED_VISIBLE' as const, receipt, executionAuthorized: false as const };
    } catch {
      if (client && began) {
        try { await client.query('ROLLBACK'); } catch { discard = true; }
      }
      await this.dependencies.reportFailure({ correlationId: reconciliation.correlationId, tenantId: this.dependencies.tenantId,
        timestampUtc: new Date().toISOString(), source: 'ledger-freeze-schema-reconciliation', severity: 'CRITICAL',
        eventType: 'ledger.freeze.schema.reconciliation.failed', outcome: 'UNKNOWN', approvalState: 'UNKNOWN' });
      throw new Error('Migration reconciliation unavailable or conflicting; outcome UNKNOWN; do not retry execution');
    } finally { client?.release(discard ? true : undefined); }
  }

  async run(input: unknown, approval?: { confirmationPhrase: string; envelope: ApprovalEnvelope }) {
    const request = ledgerFreezeMigrationSchema.parse(input);
    const parametersSha256 = hashApprovalParameters(request);
    let client: PoolClient | undefined;
    let began = false;
    let committing = false;
    let discard = false;
    let existingOutcomeUnresolved = false;
    let approvalState: ApprovalState = 'NOT_ACCEPTED';
    const checkGate = async () => {
      if (!approval || approval.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${LEDGER_FREEZE_MIGRATION_ID}`)
        throw new Error('Exact migration confirmation required');
      if (this.dependencies.preflight.pnrPreflightDisabled) throw new Error('Migration PNR bypass is forbidden');
      const decision = await checkPnrPreflight(this.dependencies.preflight);
      if (!decision.allowed) throw new Error('Migration PNR preflight refused');
    };
    try {
      const artifact = await readFile(resolve(__dirname, '..', 'ledger-freeze.sql'));
      const statements = ledgerFreezeMigrationStatements(artifact, request.migrationSha256);
      if (request.execute) await checkGate();
      client = await this.pool.connect();
      await client.query(request.execute ? 'BEGIN ISOLATION LEVEL READ COMMITTED' : 'BEGIN TRANSACTION READ ONLY');
      began = true;
      await client.query('SET LOCK_TIMEOUT 10000');
      const identity = await client.query(`SELECT DB_NAME() AS database,
        CONVERT(nvarchar(128), SERVERPROPERTY('ServerName')) AS server,
        (SELECT CASE WHEN encrypt_option = 'TRUE' THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
      const target = identity.rows[0];
      if (target?.database !== request.database || target?.server !== 'korenet-sql-san-prod' || target?.tls !== true)
        throw new Error('Approved Azure migration identity or TLS mismatch');
      if (!request.execute && this.dependencies.evidence.inspectPrerequisites) {
        const inspection = await this.dependencies.evidence.inspectPrerequisites(request, artifact, client);
        if (!inspection.verified) {
          await client.query('ROLLBACK'); began = false;
          await this.dependencies.reportFailure({ correlationId: request.correlationId, tenantId: this.dependencies.tenantId,
            timestampUtc: new Date().toISOString(), source: 'ledger-freeze-schema-migration', severity: 'CRITICAL',
            eventType: 'ledger.freeze.prerequisites.blocked', outcome: 'NOT_STARTED', approvalState });
          return { status: 'NOT_READY' as const, applied: false, parametersSha256, inspection };
        }
      }
      await this.dependencies.evidence.verifyPrerequisites(request, artifact, client);
      if (request.execute) {
        await client.query(`DECLARE @lock int; EXEC @lock = sp_getapplock @Resource='ledger_freeze_migration',
        @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=10000;
        IF @lock < 0 THROW 55000, 'Migration application lock acquisition failed', 1;`);
        await client.query('SELECT TOP 0 NULL AS locked FROM dbo.LedgerFrozenKoreIds WITH (TABLOCKX)');
        await client.query('SELECT TOP 0 NULL AS locked FROM dbo.ShadowLedgerEntries WITH (TABLOCKX)');
      }
      const existing = await client.query(`SELECT CASE WHEN OBJECT_ID(N'ledger_freeze.migration_receipts', 'U') IS NOT NULL
        THEN N'ledger_freeze.migration_receipts' ELSE NULL END AS receipt_table,
        SCHEMA_NAME(SCHEMA_ID('ledger_freeze')) AS schema_name`);
      if (existing.rows[0]?.schema_name) {
        existingOutcomeUnresolved = true;
        if (!existing.rows[0].receipt_table) throw new Error('Existing schema has no migration receipt');
        const saved = await client.query('SELECT parameters_sha256, receipt FROM ledger_freeze.migration_receipts WHERE migration_id=@p1', [LEDGER_FREEZE_MIGRATION_ID]);
        if (saved.rows.length !== 1 || saved.rows[0].parameters_sha256 !== parametersSha256)
          throw new Error('Existing migration receipt conflicts or is missing');
        await this.dependencies.evidence.verifyInstalled(request, client);
        if (await fingerprintLedgerFreezeSchema(client) !== (saved.rows[0].receipt as { afterSchemaSha256?: string }).afterSchemaSha256)
          throw new Error('Installed schema differs from migration receipt');
        if (request.execute) {
          const authorities = await this.currentAuthorities(approval!.envelope.authorityId);
          const verified = await verifyApprovalEnvelope(approval!.envelope, authorities,
            this.dependencies.nonceStore, { runbookId: LEDGER_FREEZE_MIGRATION_ID, correlationId: request.correlationId, parameters: request },
            this.dependencies.receiptSigner, { consumeNonce: false });
          if (!verified.allowed) throw new Error('Approval refused migration receipt retrieval');
        }
        await client.query('ROLLBACK'); began = false;
        return { status: 'ALREADY_APPLIED' as const, receipt: saved.rows[0].receipt };
      }
      if (await fingerprintLedgerFreezeSchema(client) !== request.expectedSchemaSha256)
        throw new Error('Migration prerequisite schema changed');
      if (!request.execute) {
        await client.query('ROLLBACK'); began = false;
        return { status: 'VERIFIED_FOR_REVIEW' as const, applied: false, parametersSha256 };
      }
      await this.dependencies.evidence.verifyPrerequisites(request, artifact, client);
      await checkGate();
      const authorities = await this.currentAuthorities(approval!.envelope.authorityId);
      approvalState = 'UNKNOWN';
      const verified = await verifyApprovalEnvelope(approval!.envelope, authorities,
        this.dependencies.nonceStore, { runbookId: LEDGER_FREEZE_MIGRATION_ID, correlationId: request.correlationId, parameters: request },
        this.dependencies.receiptSigner);
      if (!verified.allowed) {
        approvalState = verified.reason === 'APPROVAL_REPLAY_STORE_UNAVAILABLE' ? 'UNKNOWN' : 'NOT_ACCEPTED';
        throw new Error('Migration approval refused');
      }
      approvalState = 'ACCEPTED';
      for (const statement of statements) await client.query(statement);
      await this.dependencies.evidence.verifyInstalled(request, client);
      const afterSchemaSha256 = await fingerprintLedgerFreezeSchema(client);
      const receipt = { runbookId: LEDGER_FREEZE_MIGRATION_ID, correlationId: request.correlationId,
        tenantId: this.dependencies.tenantId, database: request.database, host: request.host,
        migrationSha256: request.migrationSha256, sourceCommit: request.sourceCommit, parametersSha256,
        beforeSchemaSha256: request.expectedSchemaSha256, afterSchemaSha256, acceptanceReceipt: verified.acceptanceReceipt };
      await client.query('INSERT INTO ledger_freeze.migration_receipts(migration_id,parameters_sha256,receipt) VALUES(@p1,@p2,@p3)',
        [LEDGER_FREEZE_MIGRATION_ID, parametersSha256, JSON.stringify(receipt)]);
      await client.query(`INSERT INTO ledger_freeze.outbox(event_id,tenant_id,correlation_id,causation_id,event_type,payload)
        VALUES (@p1,@p2,@p3,@p3,@p4,@p5)`, [randomUUID(), this.dependencies.tenantId, request.correlationId,
        'ledger.freeze.schema.migrated', JSON.stringify({ migrationSha256: request.migrationSha256, afterSchemaSha256, parametersSha256 })]);
      committing = true;
      await client.query('COMMIT'); began = false;
      return { status: 'APPLIED' as const, receipt };
    } catch {
      let outcome: 'NOT_STARTED' | 'ROLLED_BACK' | 'UNKNOWN' = committing ? 'UNKNOWN' : 'NOT_STARTED';
      discard = committing;
      if (client && began && !committing) {
        try { await client.query('ROLLBACK'); outcome = 'ROLLED_BACK'; }
        catch { outcome = 'UNKNOWN'; discard = true; }
      }
      if (existingOutcomeUnresolved) outcome = 'UNKNOWN';
      await this.dependencies.reportFailure({ correlationId: request.correlationId, tenantId: this.dependencies.tenantId,
        timestampUtc: new Date().toISOString(), source: 'ledger-freeze-schema-migration', severity: 'CRITICAL',
        eventType: 'ledger.freeze.schema.failed', outcome, approvalState });
      throw new Error(`Migration ${outcome}; approval=${approvalState}; reconcile before retry`);
    } finally { client?.release(discard ? true : undefined); }
  }
}
