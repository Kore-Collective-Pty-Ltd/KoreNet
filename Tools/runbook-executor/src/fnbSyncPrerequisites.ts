import { createHash } from 'node:crypto';
import { Pool, type PoolClient } from 'pg';
import { z } from 'zod';
import { verifyApprovalEnvelope, type ApprovalEnvelope, type ApprovalNonceStore,
  type TrustedAuthority } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { checkPnrPreflight, type PreflightConfig } from './pnrPreflight';
import { loadPreflightConfigFromEnv } from './pnrPreflight';
import { ledgerFreezePoolConfig } from './ledgerFreezePersistence';

export const FNB_SYNC_PREREQUISITES_ID = 'RB-FNB-SYNC-PREREQUISITES-001';
export const FNB_SYNC_PREREQUISITE_STATEMENTS = Object.freeze([
  `ALTER TABLE railsync.bank_shadow_ledger ADD COLUMN IF NOT EXISTS stream_id text,
    ADD COLUMN IF NOT EXISTS sequence_number bigint`,
  `DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE
      conrelid='railsync.bank_shadow_ledger'::regclass
      AND conname='bank_shadow_ledger_sequence_pairing_ck') THEN
      ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT bank_shadow_ledger_sequence_pairing_ck
      CHECK ((stream_id IS NULL AND sequence_number IS NULL) OR
        (stream_id IS NOT NULL AND sequence_number IS NOT NULL AND sequence_number > 0));
    END IF;
  END $$`,
  `CREATE INDEX IF NOT EXISTS bank_shadow_ledger_stream_sequence_idx
    ON railsync.bank_shadow_ledger (stream_id, sequence_number DESC) WHERE stream_id IS NOT NULL`,
  `CREATE UNIQUE INDEX IF NOT EXISTS bank_shadow_ledger_stream_position_uq
    ON railsync.bank_shadow_ledger (stream_id, sequence_number) WHERE stream_id IS NOT NULL`,
  'GRANT SELECT ON public."LedgerEntries" TO fnb_agent_node',
  'GRANT SELECT ON public.linked_bank_accounts TO fnb_agent_node',
]);
export const FNB_SYNC_PREREQUISITES_SHA256 = createHash('sha256')
  .update(JSON.stringify(FNB_SYNC_PREREQUISITE_STATEMENTS)).digest('hex');

const requestSchema = z.object({
  tenantId: z.string().uuid(), correlationId: z.string().uuid(),
  execute: z.boolean().default(false),
  statementsSha256: z.literal(FNB_SYNC_PREREQUISITES_SHA256),
  executionIntentObject: z.object({
    runbookId: z.literal(FNB_SYNC_PREREQUISITES_ID),
    requestedAction: z.literal('APPLY_FNB_SYNC_PREREQUISITES'),
    movesMoney: z.literal(false), enablesPaymentRails: z.literal(false),
  }).strict(),
}).strict();

type AuditEvent = {
  runbookId: string; tenantId: string; correlationId: string; causationId: string;
  timestampUtc: string; source: string; statementsSha256: string;
  eventType: string; outcome: string; severity: 'INFO' | 'HIGH';
};
type Dependencies = {
  tenantId: string; preflight: PreflightConfig;
  currentAuthorities(authorityId: string): Promise<readonly TrustedAuthority[]>;
  nonceStore: ApprovalNonceStore; receiptSigner: ApprovalReceiptSigner;
  report(event: AuditEvent): Promise<void>;
  assertPoolHealthy?(): void;
};

export function fnbSyncOuterApprovalOptions(runbookId: string) {
  return runbookId === FNB_SYNC_PREREQUISITES_ID ? { consumeNonce: false } : undefined;
}

export async function dispatchFnbSyncPrerequisites(
  input: unknown, correlationId: string, confirmationPhrase: string, envelope: ApprovalEnvelope,
  dependencies: Omit<Dependencies, 'tenantId' | 'preflight'> & { env: NodeJS.ProcessEnv },
) {
  const request = requestSchema.parse(input);
  const tenantId = z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
  if (request.tenantId !== tenantId || request.correlationId !== correlationId)
    throw new Error('FNB prerequisite dispatch binding mismatch');
  const runtime = { ...dependencies, tenantId, preflight: loadPreflightConfigFromEnv(dependencies.env) };
  if (!request.execute) {
    const pool = new Pool();
    try { return await new FnbSyncPrerequisites(pool, runtime).run(request); }
    finally { await pool.end(); }
  }
  const config = ledgerFreezePoolConfig({ ...dependencies.env,
    LEDGER_FREEZE_PG_HOST: 'korenetprog.postgres.database.azure.com',
    LEDGER_FREEZE_PG_DATABASE: 'korenet_fabric' });
  const pool = new Pool({ ...config, max: 1, connectionTimeoutMillis: 15000,
    query_timeout: 35000, application_name: 'fnb-sync-prerequisites' });
  let poolFailed = false;
  pool.on('error', () => { poolFailed = true; });
  try {
    return await new FnbSyncPrerequisites(pool, { ...runtime,
      assertPoolHealthy: () => { if (poolFailed) throw new Error('Prerequisite pool unavailable'); },
    }).run(request, { confirmationPhrase, envelope });
  } finally { await pool.end(); }
}

async function triggers(client: PoolClient): Promise<string> {
  const result = await client.query(`SELECT tgname, tgenabled, pg_get_triggerdef(oid) AS definition
    FROM pg_trigger WHERE tgrelid='railsync.bank_shadow_ledger'::regclass AND NOT tgisinternal
    ORDER BY tgname`);
  for (const name of ['bank_shadow_ledger_immutable_observation', 'bank_shadow_ledger_no_delete']) {
    if (!result.rows.some(row => row.tgname === name && row.tgenabled === 'O'))
      throw new Error('Required observation protection absent');
  }
  return JSON.stringify(result.rows);
}

export async function verifyFnbSyncPrerequisites(client: PoolClient): Promise<void> {
  const columns = await client.query(`SELECT attname, format_type(atttypid,atttypmod) AS type
    FROM pg_attribute WHERE attrelid='railsync.bank_shadow_ledger'::regclass
    AND attname IN ('stream_id','sequence_number') AND NOT attisdropped ORDER BY attname`);
  if (JSON.stringify(columns.rows) !== JSON.stringify([
    { attname: 'sequence_number', type: 'bigint' }, { attname: 'stream_id', type: 'text' },
  ])) throw new Error('Sequence column types differ');
  const constraints = await client.query(`SELECT convalidated, pg_get_constraintdef(oid) AS definition
    FROM pg_constraint WHERE conrelid='railsync.bank_shadow_ledger'::regclass
    AND conname='bank_shadow_ledger_sequence_pairing_ck' AND contype='c'`);
  const normalize = (text: string) => text.replace(/\s/g, '');
  const check = constraints.rows[0];
  if (constraints.rows.length !== 1 || check.convalidated !== true || normalize(check.definition) !==
    normalize('CHECK ((((stream_id IS NULL) AND (sequence_number IS NULL)) OR ((stream_id IS NOT NULL) AND (sequence_number IS NOT NULL) AND (sequence_number > 0))))'))
    throw new Error('Sequence constraint differs');
  const indexes = await client.query(`SELECT indexrelid::regclass::text AS name,
    pg_get_indexdef(indexrelid) AS definition, indisvalid
    FROM pg_index WHERE indrelid='railsync.bank_shadow_ledger'::regclass`);
  for (const [name, unique, descending] of [
    ['bank_shadow_ledger_stream_sequence_idx', '', ' DESC'],
    ['bank_shadow_ledger_stream_position_uq', 'UNIQUE ', ''],
  ]) {
    const expected = `CREATE ${unique}INDEX ${name} ON railsync.bank_shadow_ledger USING btree (stream_id, sequence_number${descending}) WHERE (stream_id IS NOT NULL)`;
    if (!indexes.rows.some(row => row.name === `railsync.${name}` && row.indisvalid === true
      && normalize(row.definition) === normalize(expected))) throw new Error('Sequence index differs');
  }
  for (const relation of ['public."LedgerEntries"', 'public.linked_bank_accounts']) {
    const result = await client.query(`SELECT has_table_privilege($1,$2,'SELECT') AS readable,
      has_any_column_privilege($1,$2,'INSERT') OR has_any_column_privilege($1,$2,'UPDATE')
      OR has_table_privilege($1,$2,'DELETE,TRUNCATE,TRIGGER,REFERENCES') AS writable`,
    ['fnb_agent_node', relation]);
    if (result.rows[0]?.readable !== true || result.rows[0]?.writable !== false)
      throw new Error('Canonical role is missing reads or has excess privileges');
  }
  for (const [schema, relation, requiredColumns] of [
    ['public', 'public."Vaults"', ['Id', 'Currency']],
    ['railsync', 'railsync.bank_vault_binding',
      ['vault_id', 'bank_id', 'environment', 'node_id', 'currency', 'revoked_at', 'permissions']],
  ] as const) {
    const result = await client.query(`SELECT required.name,
      COALESCE(has_schema_privilege($1,to_regnamespace($4),'USAGE'),false)
      AND CASE WHEN attribute.attnum IS NULL THEN false
        ELSE has_column_privilege($1,to_regclass($2),attribute.attnum,'SELECT') END AS readable
      FROM unnest($3::text[]) AS required(name)
      LEFT JOIN pg_attribute attribute ON attribute.attrelid=to_regclass($2)
        AND attribute.attname=required.name AND attribute.attnum>0 AND NOT attribute.attisdropped`,
    ['fnb_agent_node', relation, requiredColumns, schema]);
    for (const column of requiredColumns) {
      const matches = result.rows.filter(row => row.name === column);
      if (matches.length !== 1 || matches[0].readable !== true)
        throw new Error(`FNB read prerequisite unavailable: ${relation}.${column}`);
    }
  }
}

export class FnbSyncPrerequisites {
  constructor(private readonly pool: Pool, private readonly dependencies: Dependencies) {}

  async run(input: unknown, approval?: { confirmationPhrase: string; envelope: ApprovalEnvelope }) {
    const request = requestSchema.parse(input);
    if (request.tenantId !== this.dependencies.tenantId) throw new Error('Prerequisite tenant mismatch');
    const audit = async (eventType: string, outcome: string, severity: 'INFO' | 'HIGH') =>
      this.dependencies.report({ runbookId: FNB_SYNC_PREREQUISITES_ID,
        tenantId: request.tenantId, correlationId: request.correlationId, causationId: request.correlationId,
        timestampUtc: new Date().toISOString(), source: 'fnb-sync-prerequisites',
        statementsSha256: request.statementsSha256, eventType, outcome, severity });
    if (!request.execute) {
      await audit('fnb.sync.prerequisites.planned', 'PLAN_ONLY', 'INFO');
      return { status: 'PLAN_ONLY', executionAuthorized: false, statementsSha256: request.statementsSha256 };
    }
    let client: PoolClient | undefined;
    let began = false;
    let commitAttempted = false;
    let committed = false;
    let discard = false;
    const gate = async () => {
      this.dependencies.assertPoolHealthy?.();
      if (!approval || approval.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${FNB_SYNC_PREREQUISITES_ID}`)
        throw new Error('Exact prerequisite confirmation required');
      if (this.dependencies.preflight.pnrPreflightDisabled ||
        !(await checkPnrPreflight(this.dependencies.preflight)).allowed)
        throw new Error('Prerequisite PNR refused');
    };
    try {
      await gate();
      const options = this.pool.options;
      if (options.host !== 'korenetprog.postgres.database.azure.com'
        || options.database !== 'korenet_fabric' || options.connectionString
        || typeof options.ssl !== 'object' || options.ssl.rejectUnauthorized !== true
        || options.ssl.checkServerIdentity)
        throw new Error('Explicit target and certificate-validated TLS required');
      client = await this.pool.connect();
      await client.query('BEGIN'); began = true;
      await client.query("SET LOCAL statement_timeout = '30s'");
      await client.query("SET LOCAL lock_timeout = '5s'");
      await client.query('SET LOCAL synchronous_commit = on');
      const identity = await client.query(`SELECT current_database() AS database,
        current_setting('azure.server_name',true) AS server,
        (SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()) AS tls`);
      if (identity.rows[0]?.database !== 'korenet_fabric' || identity.rows[0]?.server !== 'korenetprog'
        || identity.rows[0]?.tls !== true) throw new Error('Prerequisite target mismatch');
      await client.query('LOCK TABLE railsync.bank_shadow_ledger IN ACCESS EXCLUSIVE MODE');
      const before = await triggers(client);
      await gate();
      const authorities = await this.dependencies.currentAuthorities(approval!.envelope.authorityId);
      const verified = await verifyApprovalEnvelope(approval!.envelope, authorities,
        this.dependencies.nonceStore,
        { runbookId: FNB_SYNC_PREREQUISITES_ID, correlationId: request.correlationId, parameters: request },
        this.dependencies.receiptSigner);
      if (!verified.allowed) throw new Error('Prerequisite approval refused');
      await audit('fnb.sync.prerequisites.accepted', 'APPROVAL_ACCEPTED', 'INFO');
      for (const statement of FNB_SYNC_PREREQUISITE_STATEMENTS) await client.query(statement);
      await verifyFnbSyncPrerequisites(client);
      if (await triggers(client) !== before) throw new Error('Observation triggers changed');
      await gate();
      commitAttempted = true;
      await client.query('COMMIT'); began = false; committed = true;
      await audit('fnb.sync.prerequisites.applied', 'COMMITTED', 'INFO');
      return { status: 'APPLIED', statementsSha256: request.statementsSha256,
        acceptanceReceipt: verified.acceptanceReceipt, financialExecution: false };
    } catch {
      let outcome = committed ? 'COMMITTED_AUDIT_FAILED' : commitAttempted ? 'UNKNOWN' : 'NOT_STARTED';
      discard = commitAttempted && !committed;
      if (client && began && !commitAttempted) {
        try { await client.query('ROLLBACK'); outcome = 'ROLLED_BACK'; }
        catch { outcome = 'UNKNOWN'; discard = true; }
      }
      await audit('fnb.sync.prerequisites.failed', outcome, 'HIGH');
      throw new Error(`FNB prerequisites ${outcome}; reconcile before retry; correlationId=${request.correlationId}`);
    } finally { client?.release(discard ? true : undefined); }
  }
}