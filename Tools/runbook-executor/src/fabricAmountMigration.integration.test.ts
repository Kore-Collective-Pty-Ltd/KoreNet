import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { Pool } from 'pg';
import { FABRIC_AMOUNT_MIGRATION_SHA256, fabricAmountMigrationBody,
  fabricAmountReceiptStatements } from './fabricAmountMigration';

// Set FABRIC_AMOUNT_TEST_PORT to a disposable postgres:16-alpine container to run these.
// The unit suite covers target, TLS, approval and PNR gating; this covers only what a real
// engine can prove: that the reviewed SQL converts losslessly and refuses to re-round money.
const port = process.env.FABRIC_AMOUNT_TEST_PORT;
const describeIfPostgres = port ? describe : describe.skip;

const artifact = readFileSync(resolve(__dirname, '..', '..', '..',
  'Fabric.Data/Migrations/20260918000002_ShadowLedgerAmountNumeric.sql'));

describeIfPostgres('fabric amount migration against a real engine', () => {
  let pool: Pool;

  beforeAll(() => {
    pool = new Pool({ host: '127.0.0.1', port: Number(port), user: 'postgres', database: 'postgres', max: 2 });
  });

  afterAll(async () => { await pool.end(); });

  async function seed(client: import('pg').PoolClient, amounts: number[]) {
    await client.query('DROP SCHEMA IF EXISTS fabric_migration CASCADE');
    await client.query('DROP TABLE IF EXISTS public."ShadowLedgerEntries"');
    await client.query('DROP TABLE IF EXISTS public."__EFMigrationsHistory"');
    await client.query(`CREATE TABLE public."ShadowLedgerEntries" (
      "EntryId" text PRIMARY KEY, "Amount" double precision, "BalanceAfter" double precision)`);
    await client.query(`CREATE TABLE public."__EFMigrationsHistory" (
      "MigrationId" varchar(150) PRIMARY KEY, "ProductVersion" varchar(32) NOT NULL)`);
    for (const [index, amount] of amounts.entries())
      await client.query('INSERT INTO public."ShadowLedgerEntries" VALUES ($1,$2,$3)',
        [`entry-${index}`, amount, amount]);
  }

  async function columnType(client: import('pg').PoolClient, column: string) {
    const result = await client.query(`SELECT format_type(atttypid, atttypmod) AS type
      FROM pg_attribute WHERE attrelid = 'public."ShadowLedgerEntries"'::regclass AND attname = $1`, [column]);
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
      const values = await client.query('SELECT "Amount"::text AS amount FROM public."ShadowLedgerEntries" ORDER BY "EntryId"');
      expect(values.rows.map(row => row.amount)).toEqual(['25000000.00000000', '0.50000000', '0.00000000']);
      const history = await client.query('SELECT 1 FROM public."__EFMigrationsHistory" WHERE "MigrationId"=$1',
        ['20260918000002_ShadowLedgerAmountNumeric']);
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

      expect(await columnType(client, 'Amount')).toBe('double precision');
      const history = await client.query('SELECT 1 FROM public."__EFMigrationsHistory"');
      expect(history.rows).toHaveLength(0);
    } finally { client.release(); }
  });

  test('the receipt table rejects mutation once written', async () => {
    const client = await pool.connect();
    try {
      await seed(client, [0]);
      await client.query('BEGIN');
      for (const statement of fabricAmountReceiptStatements()) await client.query(statement);
      await client.query('INSERT INTO fabric_migration.receipts(migration_id,parameters_sha256,receipt) VALUES($1,$2,$3::jsonb)',
        ['RB-FABRICDB-AMOUNT-MIGRATE-001', 'a'.repeat(64), JSON.stringify({ test: true })]);
      await client.query('COMMIT');

      await expect(client.query('UPDATE fabric_migration.receipts SET parameters_sha256=$1', ['b'.repeat(64)]))
        .rejects.toMatchObject({ code: '55000' });
      await expect(client.query('DELETE FROM fabric_migration.receipts')).rejects.toMatchObject({ code: '55000' });
    } finally { client.release(); }
  });
});
