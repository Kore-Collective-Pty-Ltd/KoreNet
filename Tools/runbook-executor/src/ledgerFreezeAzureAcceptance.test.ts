import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { Pool, type PoolClient } from './sqlFacade';
import { ledgerFreezePoolConfig } from './ledgerFreezePersistence';
import { LEDGER_FREEZE_MIGRATION_SHA256, ledgerFreezeMigrationStatements } from './ledgerFreezeSchemaMigration';

function acceptanceConfig(env: NodeJS.ProcessEnv) {
  const host = env.LEDGER_FREEZE_TEST_HOST;
  const database = env.LEDGER_FREEZE_TEST_DATABASE;
  if (!host || host.toLowerCase() === 'korenet-sql-san-prod.database.windows.net'
    || !host.toLowerCase().endsWith('.database.windows.net')
    || !database || !/^ledger_freeze_acceptance_[a-z0-9_]+$/.test(database)
    || env.LEDGER_FREEZE_TEST_WRITE_APPROVAL !== `ALLOW EMPTY AZURE TEST DATABASE: ${host}/${database}`)
    throw new Error('Explicit disposable Azure test database approval required; production is forbidden');
  return { ...ledgerFreezePoolConfig({
    EXECUTOR_SQL_CONNECTION_STRING: env.LEDGER_FREEZE_TEST_SQL_URL,
    LEDGER_FREEZE_SQL_SERVER: host, LEDGER_FREEZE_SQL_DATABASE: database,
  }), pool: { max: 8, min: 0, idleTimeoutMillis: 30000 }, requestTimeout: 30000 };
}

describe('Azure acceptance target guards, no network', () => {
  test('acceptance uses the full migration schema including immutable private receipts', () => {
    const statements = ledgerFreezeMigrationStatements(
      readFileSync(resolve(__dirname, '..', 'ledger-freeze.sql')), LEDGER_FREEZE_MIGRATION_SHA256);
    expect(statements).toHaveLength(4);
    expect(statements[0]).toContain('CREATE SCHEMA ledger_freeze');
    expect(statements[1]).toContain('CREATE TABLE ledger_freeze.migration_receipts');
    expect(statements[2]).toBe('REVOKE ALL ON OBJECT::ledger_freeze.migration_receipts FROM public');
    expect(statements[3]).toContain('AFTER UPDATE, DELETE');
    expect(statements[3]).toContain('ledger_freeze.migration_receipts_immutable');
  });
  const env = {
    LEDGER_FREEZE_TEST_HOST: 'test-sql.database.windows.net',
    LEDGER_FREEZE_TEST_DATABASE: 'ledger_freeze_acceptance_example',
    LEDGER_FREEZE_TEST_SQL_URL: 'Server=tcp:test-sql.database.windows.net,1433;Database=ledger_freeze_acceptance_example;User Id=test-user;Password=test;Encrypt=True;TrustServerCertificate=False',
    LEDGER_FREEZE_TEST_WRITE_APPROVAL: 'ALLOW EMPTY AZURE TEST DATABASE: test-sql.database.windows.net/ledger_freeze_acceptance_example',
  };
  test('accepts only explicit disposable target configuration with validated TLS', () => {
    expect(acceptanceConfig(env).options).toEqual(expect.objectContaining({ encrypt: true, trustServerCertificate: false }));
  });
  test.each([
    { LEDGER_FREEZE_TEST_HOST: 'korenet-sql-san-prod.database.windows.net' },
    { LEDGER_FREEZE_TEST_HOST: 'test.postgres.database.azure.com' },
    { LEDGER_FREEZE_TEST_DATABASE: 'KoreNetProd' },
    { LEDGER_FREEZE_TEST_WRITE_APPROVAL: '' },
    { LEDGER_FREEZE_TEST_SQL_URL: 'Server=tcp:localhost,1433;Database=ledger_freeze_acceptance_example;Encrypt=True' },
    { LEDGER_FREEZE_TEST_SQL_URL: 'Server=tcp:test-sql.database.windows.net,1433;Database=ledger_freeze_acceptance_example;Encrypt=True;TrustServerCertificate=True' },
  ])('refuses unsafe or inconsistent target %j', changes => {
    expect(() => acceptanceConfig({ ...env, ...changes })).toThrow();
  });
});

const integration = process.env.LEDGER_FREEZE_TEST_SQL_URL ? describe : describe.skip;
integration('Azure SQL freeze acceptance: synthetic fixtures only, database retained', () => {
  let pool: Pool;
  const entry = (client: Pool | PoolClient, koreId: string, vaultId: string) => client.query(
    `INSERT INTO dbo.ShadowLedgerEntries
     (EntryId,KoreId,VaultId,EntryType,Amount,Currency,Direction,CreatedAt,EntryHash,BalanceAfter)
     VALUES ($1,$2,$3,'TEST_ONLY',0,'USD','CREDIT',SYSDATETIME(),$4,0)`,
    [randomUUID(), koreId, vaultId, randomUUID()]);
  const sessionId = (client: Pool | PoolClient) =>
    client.query('SELECT @@SPID AS pid').then(result => result.rows[0].pid as number);
  const blockerOf = async (sessionIdValue: number) =>
    (await pool.query('SELECT blocking_session_id AS blocker FROM sys.dm_exec_requests WHERE session_id=$1',
      [sessionIdValue])).rows[0]?.blocker as number | undefined;
  beforeAll(async () => {
    const config = acceptanceConfig(process.env);
    pool = new Pool(config);
    const identity = await pool.query(`SELECT DB_NAME() AS [database],
      CONVERT(nvarchar(256), SERVERPROPERTY('ServerName')) AS [server],
      (SELECT CASE WHEN encrypt_option = 'TRUE' THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END
       FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
    expect(identity.rows).toEqual([{ database: config.database, server: config.server!.split('.')[0], tls: true }]);
    const objects = await pool.query(`SELECT
      CASE WHEN EXISTS(SELECT 1 FROM sys.objects WHERE is_ms_shipped = 0 AND type IN ('U','V','SN','IF','TF','TR'))
        THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END AS populated,
      CASE WHEN SCHEMA_ID(N'ledger_freeze') IS NOT NULL THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END AS installed`);
    expect(objects.rows).toEqual([{ populated: false, installed: false }]);
    const statements = ledgerFreezeMigrationStatements(readFileSync(resolve(__dirname, '..', 'ledger-freeze.sql')), LEDGER_FREEZE_MIGRATION_SHA256);
    const client = await pool.connect();
    try {
      await client.query('BEGIN');
      await client.query(`CREATE TABLE dbo.LedgerFrozenKoreIds (
        KoreId varchar(50) PRIMARY KEY, FrozenAt datetime2 NOT NULL, Reason nvarchar(max) NOT NULL);
        CREATE TABLE dbo.ShadowLedgerEntries (
        EntryId varchar(50) PRIMARY KEY, KoreId varchar(50) NOT NULL, VaultId varchar(100) NOT NULL,
        EntryType nvarchar(max) NOT NULL, Amount float NOT NULL, Currency nvarchar(max) NOT NULL,
        Direction nvarchar(max) NOT NULL, CreatedAt datetime2 NOT NULL, PreviousEntryHash nvarchar(max),
        EntryHash nvarchar(max) NOT NULL, BalanceAfter float NOT NULL)`);
      for (const statement of statements) await client.query(statement);
      await client.query('COMMIT');
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally { client.release(); }
  }, 60000);
  afterAll(async () => { await pool?.end(); });

  test('migration receipts reject history changes and grant no public role privileges', async () => {
    const migrationId = `TEST_ONLY_${randomUUID()}`;
    await pool.query('INSERT INTO ledger_freeze.migration_receipts VALUES ($1,$2,$3)',
      [migrationId, 'a'.repeat(64), JSON.stringify({ testOnly: true })]);
    await expect(pool.query('UPDATE ledger_freeze.migration_receipts SET receipt=$1 WHERE migration_id=$2',
      ['{}', migrationId])).rejects.toMatchObject({ code: '55000' });
    await expect(pool.query('DELETE FROM ledger_freeze.migration_receipts WHERE migration_id=$1',
      [migrationId])).rejects.toMatchObject({ code: '55000' });
    const result = await pool.query(`SELECT CASE WHEN EXISTS (
      SELECT 1 FROM sys.database_permissions
      WHERE class = 1 AND major_id = OBJECT_ID(N'ledger_freeze.migration_receipts')
        AND grantee_principal_id = DATABASE_PRINCIPAL_ID(N'public') AND state IN ('G','W')
    ) THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END AS public_grants`);
    expect(result.rows).toEqual([{ public_grants: false }]);
  });

  test.each(['COMMIT', 'ROLLBACK'] as const)('a waiting writer observes the freeze transaction %s', async outcome => {
    const koreId = randomUUID(); const freezer = await pool.connect(); const writer = await pool.connect();
    let attempt: Promise<{ code?: string; success: boolean }> | undefined;
    try {
      await freezer.query('BEGIN ISOLATION LEVEL READ COMMITTED');
      const freezerPid = await sessionId(freezer);
      await freezer.query('INSERT INTO dbo.LedgerFrozenKoreIds (KoreId,FrozenAt,Reason) VALUES ($1,SYSDATETIME(),$2)', [koreId, 'TEST_ONLY']);
      const pid = await sessionId(writer);
      attempt = entry(writer, koreId, 'test-vault').then(() => ({ success: true }), error => ({ success: false, code: error.code }));
      let blocked = false;
      for (let check = 0; check < 50 && !blocked; check++) {
        blocked = (await blockerOf(pid)) === freezerPid;
      }
      expect(blocked).toBe(true);
      await freezer.query(outcome);
      expect(await attempt).toEqual(outcome === 'COMMIT' ? { success: false, code: '55000' } : { success: true });
      const saved = await pool.query(`SELECT CASE WHEN EXISTS(SELECT 1 FROM dbo.ShadowLedgerEntries WHERE KoreId=$1)
        THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END AS present`, [koreId]);
      expect(saved.rows[0].present).toBe(outcome === 'ROLLBACK');
    } finally {
      await freezer.query('ROLLBACK');
      if (attempt) await attempt;
      freezer.release(); writer.release();
    }
  }, 30000);

  test('release is vault-specific and historical entries cannot be updated or deleted', async () => {
    const koreId = randomUUID(); const tenantId = randomUUID(); const key = randomUUID();
    const frozen = await pool.query(`INSERT INTO dbo.LedgerFrozenKoreIds (KoreId,FrozenAt,Reason)
      OUTPUT CONVERT(nvarchar(64), INSERTED.FreezeVersion) AS version VALUES ($1,SYSDATETIME(),$2)`, [koreId, 'TEST_ONLY']);
    await pool.query(`INSERT INTO ledger_freeze.operations
      (tenant_id,idempotency_sha256,parameters_sha256,correlation_id,action,result)
      VALUES($1,$2,$3,$4,'release','{}')`, [tenantId, key, 'a'.repeat(64), randomUUID()]);
    await pool.query(`INSERT INTO ledger_freeze.releases
      (kore_id,operational_vault_id,freeze_version,mapping_id,mapping_revision,tenant_id,idempotency_sha256)
      VALUES($1,'test-vault-a',$2,$3,1,$4,$5)`, [koreId, frozen.rows[0].version, randomUUID(), tenantId, key]);
    await entry(pool, koreId, 'test-vault-a');
    await expect(entry(pool, koreId, 'test-vault-b')).rejects.toMatchObject({ code: '55000' });
    await expect(pool.query('UPDATE dbo.ShadowLedgerEntries SET Amount=1 WHERE KoreId=$1', [koreId])).rejects.toMatchObject({ code: '55000' });
    await expect(pool.query('DELETE FROM dbo.LedgerFrozenKoreIds WHERE KoreId=$1', [koreId])).rejects.toMatchObject({ code: '55000' });
  });

  test('rollback removes the pending seed; a new pool sees the committed seed', async () => {
    const koreId = randomUUID(); const client = await pool.connect();
    try { await client.query('BEGIN'); await entry(client, koreId, 'test-vault'); await client.query('ROLLBACK'); }
    finally { client.release(); }
    expect((await pool.query('SELECT CAST(COUNT(*) AS int) AS count FROM dbo.ShadowLedgerEntries WHERE KoreId=$1', [koreId])).rows[0].count).toBe(0);
    await entry(pool, koreId, 'test-vault');
    const reconnected = new Pool(acceptanceConfig(process.env));
    try {
      expect((await reconnected.query('SELECT CAST(COUNT(*) AS int) AS count FROM dbo.ShadowLedgerEntries WHERE KoreId=$1', [koreId])).rows[0].count).toBe(1);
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
    const result = await pool.query(`SELECT CASE WHEN EXISTS(SELECT 1 FROM dbo.ShadowLedgerEntries WHERE KoreId=$1)
      THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END AS present`, [koreId]);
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
        CASE WHEN EXISTS(SELECT 1 FROM ledger_freeze.operations WHERE tenant_id=$1 AND idempotency_sha256=$2)
          THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END AS operation,
        CASE WHEN EXISTS(SELECT 1 FROM ledger_freeze.outbox WHERE event_id=$3)
          THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END AS event`, [tenantId, key, eventId]);
      expect(result.rows).toEqual([{ operation: outcome === 'COMMIT', event: outcome === 'COMMIT' }]);
    } finally { await reconnected.end(); }
  });

  test('a waiting control transaction observes committed mapping revocation after acquiring the writer lock', async () => {
    const mappingId = randomUUID(); const tenantId = randomUUID(); const vaultId = randomUUID();
    await pool.query(`INSERT INTO ledger_freeze.mappings
      (mapping_id,revision,state,tenant_id,operational_registry,operational_vault_id,action,binding,expires_at)
      VALUES ($1,1,'ACTIVE',$2,'dbo.Vaults',$3,'RELEASE','{}',DATEADD(hour,1,SYSDATETIME()))`,
    [mappingId, tenantId, vaultId]);
    const revoker = await pool.connect(); const observer = await pool.connect();
    let lockAttempt: Promise<{ acquired: boolean; code?: string }> | undefined;
    try {
      await revoker.query('BEGIN ISOLATION LEVEL READ COMMITTED');
      const revokerPid = await sessionId(revoker);
      await revoker.query("UPDATE ledger_freeze.mappings SET state='REVOKED',revision=2 WHERE mapping_id=$1", [mappingId]);
      await observer.query('BEGIN ISOLATION LEVEL READ COMMITTED');
      const observerPid = await sessionId(observer);
      lockAttempt = observer.query(`DECLARE @rc int; EXEC @rc = sp_getapplock @Resource='ledger_freeze_writer',
        @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=30000;
        IF @rc < 0 THROW 55000, 'Writer lock unavailable', 1;`)
        .then(() => ({ acquired: true }), error => ({ acquired: false, code: error.code }));
      let blocked = false;
      for (let check = 0; check < 50 && !blocked; check++) {
        blocked = (await blockerOf(observerPid)) === revokerPid;
      }
      expect(blocked).toBe(true);
      await revoker.query('COMMIT');
      expect(await lockAttempt).toEqual({ acquired: true });
      const result = await observer.query(`SELECT state, CONVERT(nvarchar(20), revision) AS revision
        FROM ledger_freeze.mappings WITH (UPDLOCK) WHERE mapping_id=$1`, [mappingId]);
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
