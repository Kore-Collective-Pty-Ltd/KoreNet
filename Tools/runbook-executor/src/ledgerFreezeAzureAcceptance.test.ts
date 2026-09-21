import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { Pool, type PoolClient } from 'pg';
import { ledgerFreezePoolConfig } from './ledgerFreezePersistence';
import { LEDGER_FREEZE_MIGRATION_SHA256, ledgerFreezeMigrationStatements } from './ledgerFreezeSchemaMigration';

function acceptanceConfig(env: NodeJS.ProcessEnv) {
  const host = env.LEDGER_FREEZE_TEST_HOST;
  const database = env.LEDGER_FREEZE_TEST_DATABASE;
  if (!host || host.toLowerCase() === 'korenetprog.postgres.database.azure.com'
    || !database || !/^ledger_freeze_acceptance_[a-z0-9_]+$/.test(database)
    || env.LEDGER_FREEZE_TEST_WRITE_APPROVAL !== `ALLOW EMPTY AZURE TEST DATABASE: ${host}/${database}`)
    throw new Error('Explicit disposable Azure test database approval required; production is forbidden');
  return { ...ledgerFreezePoolConfig({
    EXECUTOR_PG_CONNECTION_STRING: env.LEDGER_FREEZE_TEST_PG_URL,
    EXECUTOR_PG_CA_PEM: env.EXECUTOR_PG_CA_PEM,
    LEDGER_FREEZE_PG_HOST: host, LEDGER_FREEZE_PG_DATABASE: database,
  }), max: 8, options: '-c synchronous_commit=on -c default_transaction_isolation=read\\ committed' };
}

describe('Azure acceptance target guards, no network', () => {
  test('acceptance uses the full migration schema including immutable private receipts', () => {
    const statements = ledgerFreezeMigrationStatements(
      readFileSync(resolve(__dirname, '..', 'ledger-freeze.sql')), LEDGER_FREEZE_MIGRATION_SHA256);
    expect(statements).toHaveLength(4);
    expect(statements[0]).toContain('CREATE SCHEMA ledger_freeze;');
    expect(statements[1]).toContain('CREATE TABLE ledger_freeze.migration_receipts');
    expect(statements[2]).toBe('REVOKE ALL ON ledger_freeze.migration_receipts FROM PUBLIC');
    expect(statements[3]).toContain('BEFORE UPDATE OR DELETE OR TRUNCATE');
    expect(statements[3]).toContain('ledger_freeze.reject_history_change()');
  });
  const env = {
    LEDGER_FREEZE_TEST_HOST: 'test.postgres.database.azure.com',
    LEDGER_FREEZE_TEST_DATABASE: 'ledger_freeze_acceptance_example',
    LEDGER_FREEZE_TEST_PG_URL: 'postgresql://test-user@test.postgres.database.azure.com/ledger_freeze_acceptance_example',
    LEDGER_FREEZE_TEST_WRITE_APPROVAL: 'ALLOW EMPTY AZURE TEST DATABASE: test.postgres.database.azure.com/ledger_freeze_acceptance_example',
  };
  test('accepts only explicit disposable target configuration with validated TLS', () => {
    expect(acceptanceConfig(env).ssl).toEqual({ rejectUnauthorized: true });
  });
  test.each([
    { LEDGER_FREEZE_TEST_HOST: 'korenetprog.postgres.database.azure.com' },
    { LEDGER_FREEZE_TEST_DATABASE: 'korenet_fabric' },
    { LEDGER_FREEZE_TEST_WRITE_APPROVAL: '' },
    { LEDGER_FREEZE_TEST_PG_URL: 'postgresql://test-user@localhost/ledger_freeze_acceptance_example' },
  ])('refuses unsafe or inconsistent target %j', changes => {
    expect(() => acceptanceConfig({ ...env, ...changes })).toThrow();
  });
});

const integration = process.env.LEDGER_FREEZE_TEST_PG_URL ? describe : describe.skip;
integration('Azure PostgreSQL freeze acceptance: synthetic fixtures only, database retained', () => {
  let pool: Pool;
  const entry = (client: Pool | PoolClient, koreId: string, vaultId: string) => client.query(
    `INSERT INTO public."ShadowLedgerEntries"
     ("EntryId","KoreId","VaultId","EntryType","Amount","Currency","Direction","CreatedAt","EntryHash","BalanceAfter")
     VALUES ($1,$2,$3,'TEST_ONLY',0,'USD','CREDIT',clock_timestamp(),$4,0)`,
    [randomUUID(), koreId, vaultId, randomUUID()]);
  beforeAll(async () => {
    const config = acceptanceConfig(process.env);
    pool = new Pool(config);
    const identity = await pool.query(`SELECT current_database() AS database,
      current_setting('azure.server_name',true) AS server,
      (SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()) AS tls`);
    expect(identity.rows).toEqual([{ database: config.database, server: config.host!.split('.')[0], tls: true }]);
    const objects = await pool.query(`SELECT EXISTS(SELECT 1 FROM pg_class relation
      JOIN pg_namespace namespace ON namespace.oid=relation.relnamespace
      WHERE namespace.nspname NOT IN ('pg_catalog','information_schema')
        AND namespace.nspname NOT LIKE 'pg_toast%' AND namespace.nspname NOT LIKE 'pg_temp%'
        AND relation.relkind IN ('r','p','v','m','S','f')) AS populated,
      to_regnamespace('ledger_freeze') IS NOT NULL AS installed`);
    expect(objects.rows).toEqual([{ populated: false, installed: false }]);
    const statements = ledgerFreezeMigrationStatements(readFileSync(resolve(__dirname, '..', 'ledger-freeze.sql')), LEDGER_FREEZE_MIGRATION_SHA256);
    const client = await pool.connect();
    try {
      await client.query('BEGIN');
      await client.query(`CREATE TABLE public."LedgerFrozenKoreIds" (
        "KoreId" varchar(50) PRIMARY KEY, "FrozenAt" timestamptz NOT NULL, "Reason" text NOT NULL);
        CREATE TABLE public."ShadowLedgerEntries" (
        "EntryId" varchar(50) PRIMARY KEY, "KoreId" varchar(50) NOT NULL, "VaultId" varchar(100) NOT NULL,
        "EntryType" text NOT NULL, "Amount" double precision NOT NULL, "Currency" text NOT NULL,
        "Direction" text NOT NULL, "CreatedAt" timestamptz NOT NULL, "PreviousEntryHash" text,
        "EntryHash" text NOT NULL, "BalanceAfter" double precision NOT NULL)`);
      for (const statement of statements) await client.query(statement);
      await client.query('COMMIT');
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally { client.release(); }
  }, 60000);
  afterAll(async () => { await pool?.end(); });

  test('migration receipts reject history changes and grant no PUBLIC table privileges', async () => {
    const migrationId = `TEST_ONLY_${randomUUID()}`;
    await pool.query('INSERT INTO ledger_freeze.migration_receipts VALUES ($1,$2,$3::jsonb)',
      [migrationId, 'a'.repeat(64), JSON.stringify({ testOnly: true })]);
    await expect(pool.query('UPDATE ledger_freeze.migration_receipts SET receipt=$1::jsonb WHERE migration_id=$2',
      ['{}', migrationId])).rejects.toMatchObject({ code: '55000' });
    await expect(pool.query('DELETE FROM ledger_freeze.migration_receipts WHERE migration_id=$1',
      [migrationId])).rejects.toMatchObject({ code: '55000' });
    await expect(pool.query('TRUNCATE ledger_freeze.migration_receipts')).rejects.toMatchObject({ code: '55000' });
    const result = await pool.query(`SELECT EXISTS (
      SELECT 1 FROM pg_class relation
      CROSS JOIN LATERAL aclexplode(COALESCE(relation.relacl, acldefault('r', relation.relowner))) privilege
      WHERE relation.oid='ledger_freeze.migration_receipts'::regclass AND privilege.grantee=0
    ) AS public_grants`);
    expect(result.rows).toEqual([{ public_grants: false }]);
  });

  test.each(['COMMIT', 'ROLLBACK'] as const)('a waiting writer observes the freeze transaction %s', async outcome => {
    const koreId = randomUUID(); const freezer = await pool.connect(); const writer = await pool.connect();
    let attempt: Promise<{ code?: string; success: boolean }> | undefined;
    try {
      await freezer.query('BEGIN ISOLATION LEVEL READ COMMITTED');
      const freezerPid = (await freezer.query('SELECT pg_backend_pid() AS pid')).rows[0].pid;
      await freezer.query('INSERT INTO public."LedgerFrozenKoreIds" VALUES ($1,clock_timestamp(),$2)', [koreId, 'TEST_ONLY']);
      const pid = (await writer.query('SELECT pg_backend_pid() AS pid')).rows[0].pid;
      attempt = entry(writer, koreId, 'test-vault').then(() => ({ success: true }), error => ({ success: false, code: error.code }));
      let blocked = false;
      for (let check = 0; check < 50 && !blocked; check++) {
        blocked = (await pool.query('SELECT $2::integer = ANY(pg_blocking_pids($1)) AS blocked', [pid, freezerPid])).rows[0].blocked;
      }
      expect(blocked).toBe(true);
      await freezer.query(outcome);
      expect(await attempt).toEqual(outcome === 'COMMIT' ? { success: false, code: '55000' } : { success: true });
      const saved = await pool.query('SELECT EXISTS(SELECT 1 FROM public."ShadowLedgerEntries" WHERE "KoreId"=$1) AS present', [koreId]);
      expect(saved.rows[0].present).toBe(outcome === 'ROLLBACK');
    } finally {
      await freezer.query('ROLLBACK');
      if (attempt) await attempt;
      freezer.release(); writer.release();
    }
  }, 30000);

  test('release is vault-specific and historical entries cannot be updated or deleted', async () => {
    const koreId = randomUUID(); const tenantId = randomUUID(); const key = randomUUID();
    const frozen = await pool.query('INSERT INTO public."LedgerFrozenKoreIds" ("KoreId","FrozenAt","Reason") VALUES ($1,clock_timestamp(),$2) RETURNING "FreezeVersion"::text AS version', [koreId, 'TEST_ONLY']);
    await pool.query(`INSERT INTO ledger_freeze.operations
      (tenant_id,idempotency_sha256,parameters_sha256,correlation_id,action,result)
      VALUES($1,$2,$3,$4,'release','{}')`, [tenantId, key, 'a'.repeat(64), randomUUID()]);
    await pool.query(`INSERT INTO ledger_freeze.releases
      (kore_id,operational_vault_id,freeze_version,mapping_id,mapping_revision,tenant_id,idempotency_sha256)
      VALUES($1,'test-vault-a',$2,$3,1,$4,$5)`, [koreId, frozen.rows[0].version, randomUUID(), tenantId, key]);
    await entry(pool, koreId, 'test-vault-a');
    await expect(entry(pool, koreId, 'test-vault-b')).rejects.toMatchObject({ code: '55000' });
    await expect(pool.query('UPDATE public."ShadowLedgerEntries" SET "Amount"=1 WHERE "KoreId"=$1', [koreId])).rejects.toMatchObject({ code: '55000' });
    await expect(pool.query('DELETE FROM public."LedgerFrozenKoreIds" WHERE "KoreId"=$1', [koreId])).rejects.toMatchObject({ code: '55000' });
  });

  test('rollback removes the pending seed; a new pool sees the committed seed', async () => {
    const koreId = randomUUID(); const client = await pool.connect();
    try { await client.query('BEGIN'); await entry(client, koreId, 'test-vault'); await client.query('ROLLBACK'); }
    finally { client.release(); }
    expect((await pool.query('SELECT count(*)::int AS count FROM public."ShadowLedgerEntries" WHERE "KoreId"=$1', [koreId])).rows[0].count).toBe(0);
    await entry(pool, koreId, 'test-vault');
    const reconnected = new Pool(acceptanceConfig(process.env));
    try {
      expect((await reconnected.query('SELECT count(*)::int AS count FROM public."ShadowLedgerEntries" WHERE "KoreId"=$1', [koreId])).rows[0].count).toBe(1);
    } finally { await reconnected.end(); }
  });

  test.each(['REPEATABLE READ', 'SERIALIZABLE'] as const)('rejects a ledger writer using %s', async isolation => {
    const client = await pool.connect(); const koreId = randomUUID();
    try {
      await client.query(`BEGIN ISOLATION LEVEL ${isolation}`);
      await expect(entry(client, koreId, 'test-vault')).rejects.toMatchObject({ code: '55000' });
    } finally {
      try { await client.query('ROLLBACK'); } finally { client.release(); }
    }
    const result = await pool.query('SELECT EXISTS(SELECT 1 FROM public."ShadowLedgerEntries" WHERE "KoreId"=$1) AS present', [koreId]);
    expect(result.rows[0].present).toBe(false);
  });

  test.each(['COMMIT', 'ROLLBACK'] as const)('operation result and outbox share transaction outcome %s', async outcome => {
    const client = await pool.connect(); const tenantId = randomUUID();
    const correlationId = randomUUID(); const eventId = randomUUID(); const key = randomUUID();
    try {
      await client.query('BEGIN ISOLATION LEVEL READ COMMITTED');
      await client.query(`INSERT INTO ledger_freeze.operations
        (tenant_id,idempotency_sha256,parameters_sha256,correlation_id,action,result)
        VALUES ($1,$2,$3,$4,'TEST_ONLY','{}')`, [tenantId, key, 'a'.repeat(64), correlationId]);
      await client.query(`INSERT INTO ledger_freeze.outbox
        (event_id,tenant_id,correlation_id,causation_id,event_type,payload)
        VALUES ($1,$2,$3,$3,'TEST_ONLY','{}')`, [eventId, tenantId, correlationId]);
      await client.query(outcome);
    } finally {
      try { await client.query('ROLLBACK'); } finally { client.release(); }
    }
    const reconnected = new Pool(acceptanceConfig(process.env));
    try {
      const result = await reconnected.query(`SELECT
        EXISTS(SELECT 1 FROM ledger_freeze.operations WHERE tenant_id=$1 AND idempotency_sha256=$2) AS operation,
        EXISTS(SELECT 1 FROM ledger_freeze.outbox WHERE event_id=$3) AS event`, [tenantId, key, eventId]);
      expect(result.rows).toEqual([{ operation: outcome === 'COMMIT', event: outcome === 'COMMIT' }]);
    } finally { await reconnected.end(); }
  });

  test('a waiting control transaction observes committed mapping revocation after acquiring the writer lock', async () => {
    const mappingId = randomUUID(); const tenantId = randomUUID(); const vaultId = randomUUID();
    await pool.query(`INSERT INTO ledger_freeze.mappings
      (mapping_id,revision,state,tenant_id,operational_registry,operational_vault_id,action,binding,expires_at)
      VALUES ($1,1,'ACTIVE',$2,'public.Vaults',$3,'RELEASE','{}',clock_timestamp()+interval '1 hour')`,
    [mappingId, tenantId, vaultId]);
    const revoker = await pool.connect(); const observer = await pool.connect();
    let lockAttempt: Promise<{ acquired: boolean; code?: string }> | undefined;
    try {
      await revoker.query('BEGIN ISOLATION LEVEL READ COMMITTED');
      const revokerPid = (await revoker.query('SELECT pg_backend_pid() AS pid')).rows[0].pid;
      await revoker.query("UPDATE ledger_freeze.mappings SET state='REVOKED',revision=2 WHERE mapping_id=$1", [mappingId]);
      await observer.query('BEGIN ISOLATION LEVEL READ COMMITTED');
      const observerPid = (await observer.query('SELECT pg_backend_pid() AS pid')).rows[0].pid;
      lockAttempt = observer.query('SELECT pg_advisory_xact_lock(7140777, 1)')
        .then(() => ({ acquired: true }), error => ({ acquired: false, code: error.code }));
      let blocked = false;
      for (let check = 0; check < 50 && !blocked; check++) {
        blocked = (await pool.query('SELECT $2::integer = ANY(pg_blocking_pids($1)) AS blocked',
          [observerPid, revokerPid])).rows[0].blocked;
      }
      expect(blocked).toBe(true);
      await revoker.query('COMMIT');
      expect(await lockAttempt).toEqual({ acquired: true });
      const result = await observer.query('SELECT state,revision::text AS revision FROM ledger_freeze.mappings WHERE mapping_id=$1 FOR UPDATE', [mappingId]);
      expect(result.rows).toEqual([{ state: 'REVOKED', revision: '2' }]);
    } finally {
      try {
        await revoker.query('ROLLBACK');
        if (lockAttempt) await lockAttempt;
      } finally {
        try { await observer.query('ROLLBACK'); } finally { revoker.release(); observer.release(); }
      }
    }
  }, 30000);
});