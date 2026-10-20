import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { TextDecoder } from 'node:util';
import type { Pool, PoolClient } from './sqlFacade';
import { z } from 'zod';
import { verifyApprovalEnvelope, hashApprovalParameters, type ApprovalEnvelope,
  type TrustedAuthority, type ApprovalNonceStore } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { checkPnrPreflight, type PreflightConfig } from './pnrPreflight';

export const FABRIC_AMOUNT_MIGRATION_ID = 'RB-FABRICDB-AMOUNT-MIGRATE-001';
export const FABRIC_AMOUNT_MIGRATION_SHA256 = 'c8e94ee83f56794b377d52913ef2cb03410b1d1edafed98182bcf7164fb9be47';
export const FABRIC_AMOUNT_MIGRATION_NAME = '20260918000002_ShadowLedgerAmountNumeric';
const artifactPath = `Fabric.Data/Migrations/SqlServer/${FABRIC_AMOUNT_MIGRATION_NAME}.sql`;
const advisoryLockName = 'fabric-amount-migration-7140778';
const digest = z.string().regex(/^[a-f0-9]{64}$/);

export const fabricAmountMigrationSchema = z.object({
  host: z.literal('korenet-sql-san-prod.database.windows.net'),
  database: z.literal('KoreNetProd'),
  migrationPath: z.literal(artifactPath),
  migrationSha256: digest,
  sourceCommit: z.string().regex(/^[a-f0-9]{40}$/),
  expectedColumnsSha256: digest,
  correlationId: z.string().uuid(),
  idempotencyKey: z.string().min(1).max(128).regex(/^\S+$/),
  execute: z.boolean(),
}).strict();
export type FabricAmountMigrationRequest = z.infer<typeof fabricAmountMigrationSchema>;

type ApprovalState = 'NOT_ACCEPTED' | 'ACCEPTED' | 'UNKNOWN';
export type FabricAmountMigrationDependencies = {
  tenantId: string;
  loadCurrentAuthorities(): Promise<readonly TrustedAuthority[]>;
  nonceStore: ApprovalNonceStore;
  receiptSigner: ApprovalReceiptSigner;
  preflight: PreflightConfig;
  reportFailure(event: { correlationId: string; tenantId: string; timestampUtc: string;
    source: string; severity: 'CRITICAL'; eventType: string;
    outcome: 'NOT_STARTED' | 'ROLLED_BACK' | 'UNKNOWN'; approvalState: ApprovalState }): Promise<void>;
};

const hash = (value: Buffer | string) => createHash('sha256').update(value).digest('hex');

/** Returns the reviewed statements with the transaction wrapper removed; the handler owns the transaction. */
export function fabricAmountMigrationBody(bytes: Buffer, expectedSha256: string): string {
  digest.parse(expectedSha256);
  if (expectedSha256 !== FABRIC_AMOUNT_MIGRATION_SHA256
    || bytes.length > 1024 * 1024 || hash(bytes) !== FABRIC_AMOUNT_MIGRATION_SHA256)
    throw new Error('Migration artifact must match the independently pinned version and request digest');
  const text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes).replace(/\r\n/g, '\n').trim();
  const opening = text === 'BEGIN TRANSACTION;' ? -1 : text.startsWith('BEGIN TRANSACTION;\n') ? 0
    : text.indexOf('\nBEGIN TRANSACTION;\n') + 1;
  if (opening <= 0 || !text.endsWith('\nCOMMIT TRANSACTION;')) throw new Error('Unexpected reviewed transaction wrapper');
  // Everything before the wrapper must be commentary; a statement there would run outside the transaction.
  if (text.slice(0, opening).split('\n').some(line => line.trim() && !line.trimStart().startsWith('--')))
    throw new Error('Unexpected statement before the reviewed transaction wrapper');
  const body = text.slice(opening + 'BEGIN TRANSACTION;\n'.length, -'\nCOMMIT TRANSACTION;'.length);
  // The reviewed artifact proves its own losslessness and refuses to re-round money.
  // Running a copy without that block would convert silently, so treat its absence as tampering.
  if (!body.includes('Refusing to convert') || !body.includes('numeric(28,8)'))
    throw new Error('Reviewed precision guard missing from migration artifact');
  return body;
}

export function fabricAmountReceiptStatements(): readonly string[] {
  return [
    `IF SCHEMA_ID(N'fabric_migration') IS NULL EXEC(N'CREATE SCHEMA fabric_migration')`,
    `IF OBJECT_ID(N'fabric_migration.receipts', N'U') IS NULL
        CREATE TABLE fabric_migration.receipts (
            migration_id nvarchar(200) NOT NULL CONSTRAINT pk_fabric_migration_receipts PRIMARY KEY,
            parameters_sha256 char(64) NOT NULL,
            receipt nvarchar(max) NOT NULL CHECK (ISJSON(receipt) = 1),
            recorded_at datetime2 NOT NULL CONSTRAINT df_fabric_migration_receipts_recorded DEFAULT sysutcdatetime())`,
    `IF NOT EXISTS (SELECT 1 FROM sys.triggers WHERE name = 'fabric_migration_receipts_immutable')
        EXEC(N'CREATE TRIGGER fabric_migration_receipts_immutable
            ON fabric_migration.receipts AFTER UPDATE, DELETE AS
            BEGIN SET NOCOUNT ON; THROW 55000, ''Immutable migration receipt'', 1; END')`,
  ];
}

/** Hashes the declared type of both monetary columns, so a converted table cannot match an unconverted expectation. */
export async function fingerprintAmountColumns(client: PoolClient): Promise<string> {
  const result = await client.query(`SELECT c.name AS column_name,
      TYPE_NAME(c.user_type_id)
        + CASE WHEN TYPE_NAME(c.user_type_id) IN (N'numeric', N'decimal')
               THEN N'(' + CONVERT(nvarchar(5), c.precision) + N',' + CONVERT(nvarchar(5), c.scale) + N')'
               WHEN TYPE_NAME(c.user_type_id) IN (N'float', N'real')
               THEN N'(' + CONVERT(nvarchar(5), c.precision) + N')'
               ELSE N'' END AS column_type,
      CONVERT(bit, CASE WHEN c.is_nullable = 0 THEN 1 ELSE 0 END) AS not_null
    FROM sys.columns c
    JOIN sys.tables t ON t.object_id = c.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    WHERE s.name = N'fabric' AND t.name = N'ShadowLedgerEntries' AND c.name IN (N'Amount', N'BalanceAfter')
    ORDER BY c.name`);
  if (result.rows.length !== 2) throw new Error('Both shadow-ledger monetary columns must be present');
  return hashApprovalParameters({ version: 1, scope: 'fabricdb-amount-columns', rows: result.rows });
}

export class FabricAmountMigration {
  constructor(private readonly pool: Pool, private readonly dependencies: FabricAmountMigrationDependencies) {
    if (!dependencies || !pool || typeof pool.connect !== 'function')
      throw new Error('Verified migration adapters are required');
    z.string().uuid().parse(dependencies.tenantId);
    const callbacks = [dependencies.reportFailure, dependencies.nonceStore?.consume, dependencies.nonceStore?.query,
      dependencies.nonceStore?.assertReady, dependencies.receiptSigner?.signPayload, dependencies.loadCurrentAuthorities];
    if (callbacks.some(callback => typeof callback !== 'function')) throw new Error('Verified migration adapters are required');
    if (!dependencies.preflight || typeof dependencies.receiptSigner.keyId !== 'string'
      || !dependencies.receiptSigner.keyId.trim()) throw new Error('Migration approval and preflight configuration is required');
  }

  private async currentAuthorities(authorityId: string): Promise<readonly TrustedAuthority[]> {
    const authorities = await this.dependencies.loadCurrentAuthorities();
    if (!Array.isArray(authorities)) throw new Error('Current authority registry unavailable');
    const matches = authorities.filter(authority => authority.authorityId === authorityId);
    if (matches.length !== 1 || !matches[0]?.enabled) throw new Error('Current execution authority unavailable or revoked');
    return authorities;
  }

  private async assertTarget(client: PoolClient, request: FabricAmountMigrationRequest) {
    const identity = await client.query(`SELECT DB_NAME() AS database,
      CONVERT(nvarchar(256), SERVERPROPERTY('ServerName')) AS server,
      (SELECT CONVERT(bit, CASE WHEN encrypt_option = 'TRUE' THEN 1 ELSE 0 END)
       FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
    const target = identity.rows[0];
    if (target?.database !== request.database || target?.server !== 'korenet-sql-san-prod' || target?.tls !== true)
      throw new Error('Approved Azure migration identity or TLS mismatch');
  }

  private async readReceipt(client: PoolClient) {
    const existing = await client.query(`SELECT CASE WHEN OBJECT_ID(N'fabric_migration.receipts', N'U') IS NOT NULL
      THEN N'fabric_migration.receipts' ELSE NULL END AS receipt_table`);
    if (!existing.rows[0]?.receipt_table) return null;
    const saved = await client.query('SELECT parameters_sha256, receipt FROM fabric_migration.receipts WHERE migration_id=@p1',
      [FABRIC_AMOUNT_MIGRATION_ID]);
    if (saved.rows.length > 1) throw new Error('Migration receipt ambiguous');
    const row = saved.rows[0];
    if (row) row.receipt = typeof row.receipt === 'string' ? JSON.parse(row.receipt) : row.receipt;
    return row ?? null;
  }

  async reconcile(input: unknown, authorizeRead: (scope: {
    tenantId: string; correlationId: string; migrationCorrelationId: string;
    runbookId: string; host: string; database: string; parametersSha256: string;
  }) => Promise<void>) {
    const reconciliation = z.object({ correlationId: z.string().uuid(),
      request: fabricAmountMigrationSchema.refine(request => request.execute, 'Original execute request required'),
    }).strict().parse(input);
    const request = reconciliation.request;
    const parametersSha256 = hashApprovalParameters(request);
    let client: PoolClient | undefined;
    let began = false;
    let discard = false;
    try {
      if (typeof authorizeRead !== 'function') throw new Error('Migration reconciliation authorization required');
      await authorizeRead({ tenantId: this.dependencies.tenantId, correlationId: reconciliation.correlationId,
        migrationCorrelationId: request.correlationId, runbookId: FABRIC_AMOUNT_MIGRATION_ID,
        host: request.host, database: request.database, parametersSha256 });
      client = await this.pool.connect();
      await client.query('BEGIN TRANSACTION READ ONLY');
      began = true;
      await this.assertTarget(client, request);
      const saved = await this.readReceipt(client);
      if (!saved) {
        await client.query('ROLLBACK'); began = false;
        return { status: 'UNKNOWN' as const,
          reason: 'No migration receipt is visible; do not infer rollback or retry execution' };
      }
      const receipt = z.object({ runbookId: z.literal(FABRIC_AMOUNT_MIGRATION_ID),
        tenantId: z.string().uuid(), correlationId: z.string().uuid(), host: z.string(), database: z.string(),
        migrationSha256: digest, sourceCommit: z.string().regex(/^[a-f0-9]{40}$/), parametersSha256: digest,
        beforeColumnsSha256: digest, afterColumnsSha256: digest,
      }).passthrough().parse(saved.receipt);
      if (saved.parameters_sha256 !== parametersSha256 || receipt.parametersSha256 !== parametersSha256
        || receipt.tenantId !== this.dependencies.tenantId || receipt.correlationId !== request.correlationId
        || receipt.host !== request.host || receipt.database !== request.database
        || receipt.migrationSha256 !== request.migrationSha256 || receipt.sourceCommit !== request.sourceCommit
        || receipt.beforeColumnsSha256 !== request.expectedColumnsSha256)
        throw new Error('Migration receipt scope or parameter conflict');
      if (await fingerprintAmountColumns(client) !== receipt.afterColumnsSha256)
        throw new Error('Installed columns differ from recorded migration outcome');
      await client.query('ROLLBACK'); began = false;
      return { status: 'COMMITTED_VISIBLE' as const, receipt, executionAuthorized: false as const };
    } catch {
      if (client && began) {
        try { await client.query('ROLLBACK'); } catch { discard = true; }
      }
      await this.dependencies.reportFailure({ correlationId: reconciliation.correlationId, tenantId: this.dependencies.tenantId,
        timestampUtc: new Date().toISOString(), source: 'fabricdb-amount-reconciliation', severity: 'CRITICAL',
        eventType: 'fabricdb.amount.reconciliation.failed', outcome: 'UNKNOWN', approvalState: 'UNKNOWN' });
      throw new Error('Migration reconciliation unavailable or conflicting; outcome UNKNOWN; do not retry execution');
    } finally { client?.release(discard ? true : undefined); }
  }

  async run(input: unknown, approval?: { confirmationPhrase: string; envelope: ApprovalEnvelope }) {
    const request = fabricAmountMigrationSchema.parse(input);
    const parametersSha256 = hashApprovalParameters(request);
    let client: PoolClient | undefined;
    let began = false;
    let committing = false;
    let discard = false;
    let existingOutcomeUnresolved = false;
    let approvalState: ApprovalState = 'NOT_ACCEPTED';
    const checkGate = async () => {
      if (!approval || approval.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${FABRIC_AMOUNT_MIGRATION_ID}`)
        throw new Error('Exact migration confirmation required');
      if (this.dependencies.preflight.pnrPreflightDisabled) throw new Error('Migration PNR bypass is forbidden');
      const decision = await checkPnrPreflight(this.dependencies.preflight);
      if (!decision.allowed) throw new Error('Migration PNR preflight refused');
    };
    try {
      const artifact = await readFile(resolve(__dirname, '..', 'fabric-amount-migration.sql'));
      const body = fabricAmountMigrationBody(artifact, request.migrationSha256);
      if (request.execute) await checkGate();
      client = await this.pool.connect();
      await client.query(request.execute ? 'BEGIN ISOLATION LEVEL READ COMMITTED' : 'BEGIN TRANSACTION READ ONLY');
      began = true;
      await this.assertTarget(client, request);
      if (request.execute) {
        await client.query(
          `DECLARE @lock int; EXEC @lock = sp_getapplock @Resource = @p1,
            @LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 10000;
           IF @lock < 0 THROW 55000, 'Migration application lock acquisition failed', 1;`,
          [advisoryLockName]);
        await client.query('SELECT TOP 0 NULL FROM fabric.ShadowLedgerEntries WITH (TABLOCKX)');
      }
      const saved = await this.readReceipt(client);
      if (saved) {
        existingOutcomeUnresolved = true;
        if (saved.parameters_sha256 !== parametersSha256) throw new Error('Existing migration receipt conflicts');
        if (await fingerprintAmountColumns(client) !== (saved.receipt as { afterColumnsSha256?: string }).afterColumnsSha256)
          throw new Error('Installed columns differ from migration receipt');
        if (request.execute) {
          const authorities = await this.currentAuthorities(approval!.envelope.authorityId);
          const verified = await verifyApprovalEnvelope(approval!.envelope, authorities, this.dependencies.nonceStore,
            { runbookId: FABRIC_AMOUNT_MIGRATION_ID, correlationId: request.correlationId, parameters: request },
            this.dependencies.receiptSigner, { consumeNonce: false });
          if (!verified.allowed) throw new Error('Approval refused migration receipt retrieval');
        }
        await client.query('ROLLBACK'); began = false;
        return { status: 'ALREADY_APPLIED' as const, receipt: saved.receipt };
      }
      const beforeColumnsSha256 = await fingerprintAmountColumns(client);
      if (beforeColumnsSha256 !== request.expectedColumnsSha256)
        throw new Error('Migration prerequisite columns changed');
      if (!request.execute) {
        await client.query('ROLLBACK'); began = false;
        return { status: 'VERIFIED_FOR_REVIEW' as const, applied: false, parametersSha256, beforeColumnsSha256 };
      }
      await checkGate();
      const authorities = await this.currentAuthorities(approval!.envelope.authorityId);
      approvalState = 'UNKNOWN';
      const verified = await verifyApprovalEnvelope(approval!.envelope, authorities, this.dependencies.nonceStore,
        { runbookId: FABRIC_AMOUNT_MIGRATION_ID, correlationId: request.correlationId, parameters: request },
        this.dependencies.receiptSigner);
      if (!verified.allowed) {
        approvalState = verified.reason === 'APPROVAL_REPLAY_STORE_UNAVAILABLE' ? 'UNKNOWN' : 'NOT_ACCEPTED';
        throw new Error('Migration approval refused');
      }
      approvalState = 'ACCEPTED';
      for (const statement of fabricAmountReceiptStatements()) await client.query(statement);
      await client.query(body);
      const afterColumnsSha256 = await fingerprintAmountColumns(client);
      if (afterColumnsSha256 === beforeColumnsSha256) throw new Error('Migration did not convert the monetary columns');
      const receipt = { runbookId: FABRIC_AMOUNT_MIGRATION_ID, correlationId: request.correlationId,
        tenantId: this.dependencies.tenantId, database: request.database, host: request.host,
        migrationSha256: request.migrationSha256, sourceCommit: request.sourceCommit, parametersSha256,
        beforeColumnsSha256, afterColumnsSha256, acceptanceReceipt: verified.acceptanceReceipt };
      await client.query('INSERT INTO fabric_migration.receipts(migration_id,parameters_sha256,receipt) VALUES(@p1,@p2,@p3)',
        [FABRIC_AMOUNT_MIGRATION_ID, parametersSha256, JSON.stringify(receipt)]);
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
        timestampUtc: new Date().toISOString(), source: 'fabricdb-amount-migration', severity: 'CRITICAL',
        eventType: 'fabricdb.amount.migration.failed', outcome, approvalState });
      throw new Error(`Migration ${outcome}; approval=${approvalState}; reconcile before retry`);
    } finally { client?.release(discard ? true : undefined); }
  }
}
