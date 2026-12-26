import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { Pool, type PoolClient } from './sqlFacade';
import { FABRIC_AMOUNT_MIGRATION_SHA256, fabricAmountMigrationBody,
  fabricAmountReceiptStatements } from './fabricAmountMigration';

// Set FABRIC_AMOUNT_TEST_CONNECTION_STRING to a disposable SQL Server / Azure SQL
// database (e.g. a mcr.microsoft.com/mssql/server container) to run these.
// The unit suite covers target, TLS, approval and PNR gating; this covers only what a real
// engine can prove: that the reviewed SQL converts losslessly and refuses to re-round money.
const connectionString = process.env.FABRIC_AMOUNT_TEST_CONNECTION_STRING;
const describeIfSqlServer = connectionString ? describe : describe.skip;

const artifact = readFileSync(resolve(__dirname, '..', '..', '..',
  'Fabric.Data/Migrations/SqlServer/20260918000002_ShadowLedgerAmountNumeric.sql'));

describeIfSqlServer('fabric amount migration against a real engine', () => {
  let pool: Pool;

  beforeAll(() => {
    pool = new Pool({ connectionString: connectionString!, max: 2 });
  });

  afterAll(async () => { await pool.end(); });

  async function seed(client: PoolClient, amounts: number[]) {
    await client.query(`IF SCHEMA_ID(N'fabric') IS NULL EXEC(N'CREATE SCHEMA fabric')`);
    await client.query(`IF OBJECT_ID(N'fabric.ShadowLedgerEntries', N'U') IS NOT NULL
      DROP TABLE fabric.ShadowLedgerEntries`);
    await client.query(`IF OBJECT_ID(N'dbo.__EFMigrationsHistory', N'U') IS NOT NULL
      DROP TABLE dbo.__EFMigrationsHistory`);
    await client.query(`IF OBJECT_ID(N'fabric_migration.receipts', N'U') IS NOT NULL
      DROP TABLE fabric_migration.receipts`);
    await client.query(`IF SCHEMA_ID(N'fabric_migration') IS NOT NULL DROP SCHEMA fabric_migration`);
    await client.query(`CREATE TABLE fabric.ShadowLedgerEntries (
      EntryId nvarchar(64) NOT NULL CONSTRAINT pk_shadow_ledger PRIMARY KEY,
      Amount float NULL, BalanceAfter float NULL)`);
    await client.query(`CREATE TABLE dbo.__EFMigrationsHistory (
      MigrationId nvarchar(150) NOT NULL CONSTRAINT pk_ef_migrations PRIMARY KEY,
      ProductVersion nvarchar(32) NOT NULL)`);
    for (const [index, amount] of amounts.entries())
      await client.query('INSERT INTO fabric.ShadowLedgerEntries (EntryId,Amount,BalanceAfter) VALUES (@p1,@p2,@p3)',
        [`entry-${index}`, amount, amount]);
  }

  async function columnType(client: PoolClient, column: string) {
    const result = await client.query(`SELECT TYPE_NAME(c.user_type_id)
        + CASE WHEN TYPE_NAME(c.user_type_id) IN (N'numeric', N'decimal')
               THEN N'(' + CONVERT(nvarchar(5), c.precision) + N',' + CONVERT(nvarchar(5), c.scale) + N')'
               WHEN TYPE_NAME(c.user_type_id) IN (N'float', N'real')
               THEN N'(' + CONVERT(nvarchar(5), c.precision) + N')'
               ELSE N'' END AS type
      FROM sys.columns c JOIN sys.tables t ON t.object_id = c.object_id
      JOIN sys.schemas s ON s.schema_id = t.schema_id
      WHERE s.name = N'fabric' AND t.name = N'ShadowLedgerEntries' AND c.name = @p1`, [column]);
    return result.rows[0]?.type as string;
  }

  test('converts lossless rows and records history and a receipt in one transaction', async () => {
    const client = await pool.connect();
    try {
      await seed(client, [25000000, 0.5, 0]);
      await client.query('BEGIN');
      for (const statement of fabricAmountReceiptStatements()) await client.query(statement);
      await client.query(fabricAmountMigrationBody(artifact, FABRIC_AMOUNT_MIGRATION_SHA256));
      await client.query('COMMIT');

      expect(await columnType(client, 'Amount')).toBe('numeric(28,8)');
      expect(await columnType(client, 'BalanceAfter')).toBe('numeric(28,8)');
      const values = await client.query(`SELECT CONVERT(nvarchar(40), Amount) AS amount
        FROM fabric.ShadowLedgerEntries ORDER BY EntryId`);
      expect(values.rows.map(row => row.amount)).toEqual(['25000000.00000000', '0.50000000', '0.00000000']);
      const history = await client.query(`SELECT 1 AS seen FROM dbo.__EFMigrationsHistory
        WHERE MigrationId = @p1`, ['20260918000002_ShadowLedgerAmountNumeric']);
      expect(history.rows).toHaveLength(1);
    } finally { client.release(); }
  });

  test('refuses a value numeric(28,8) cannot hold and leaves the column unconverted', async () => {
    const client = await pool.connect();
    try {
      await seed(client, [0.123456789]);
      await client.query('BEGIN');
      await expect(client.query(fabricAmountMigrationBody(artifact, FABRIC_AMOUNT_MIGRATION_SHA256)))
        .rejects.toMatchObject({ code: '55000' });
      await client.query('ROLLBACK');

      expect(await columnType(client, 'Amount')).toBe('float(53)');
      const history = await client.query('SELECT 1 AS seen FROM dbo.__EFMigrationsHistory');
      expect(history.rows).toHaveLength(0);
    } finally { client.release(); }
  });

  test('the receipt table rejects mutation once written', async () => {
    const client = await pool.connect();
    try {
      await seed(client, [0]);
      await client.query('BEGIN');
      for (const statement of fabricAmountReceiptStatements()) await client.query(statement);
      await client.query('INSERT INTO fabric_migration.receipts(migration_id,parameters_sha256,receipt) VALUES(@p1,@p2,@p3)',
        ['RB-FABRICDB-AMOUNT-MIGRATE-001', 'a'.repeat(64), JSON.stringify({ test: true })]);
      await client.query('COMMIT');

      await expect(client.query('UPDATE fabric_migration.receipts SET parameters_sha256=@p1', ['b'.repeat(64)]))
        .rejects.toMatchObject({ code: '55000' });
      await expect(client.query('DELETE FROM fabric_migration.receipts')).rejects.toMatchObject({ code: '55000' });
    } finally { client.release(); }
  });
});
