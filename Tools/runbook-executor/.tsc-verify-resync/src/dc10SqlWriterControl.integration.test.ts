import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import sql from 'mssql';
import { Dc10SqlWriterControl } from './dc10SqlWriterControl';

const configuration = process.env['EXECUTOR_TEST_SQL_CONFIG'];
const integration = configuration ? describe : describe.skip;

integration('DC10 writer interlock on isolated SQL Server', () => {
  let admin: sql.ConnectionPool;
  let pool: sql.ConnectionPool;
  let controllerPool: sql.ConnectionPool;
  let created = false;
  const freezeInput = { domains: ['PAYMENT_LIFECYCLE'], correlationId: randomUUID(), writerPrincipals: ['dc10_writer_test'] };

  beforeAll(async () => {
    const config = JSON.parse(configuration!) as sql.config;
    if (config.server !== '127.0.0.1' || config.database !== 'executor_test'
      || !Number.isInteger(config.port) || config.port === 1433) {
      throw new Error('Integration SQL Server must use a disposable loopback port and executor_test');
    }
    admin = await new sql.ConnectionPool({ ...config, database: 'master' }).connect();
    const existing = await admin.request().query("SELECT DB_ID(N'executor_test') AS database_id");
    if (existing.recordset[0].database_id !== null) throw new Error('Refusing to replace an existing integration database');
    await admin.request().query('CREATE DATABASE executor_test');
    created = true;
    pool = await new sql.ConnectionPool({ ...config, pool: { min: 0, max: 4 } }).connect();
    controllerPool = await new sql.ConnectionPool({ ...config, pool: { min: 0, max: 2 },
      options: { ...config.options, appName: 'dc10-freeze-integration' } }).connect();
    await pool.request().batch(`
      CREATE SCHEMA payments;
    `);
    await pool.request().batch('CREATE SCHEMA settlement;');
    await pool.request().batch('CREATE SCHEMA ledger;');
    await pool.request().batch('CREATE SCHEMA reconciliation;');
    await pool.request().batch(`
      CREATE TABLE payments.payment_instructions (record_id int NOT NULL PRIMARY KEY);
      CREATE TABLE settlement.bank_statements (record_id int NOT NULL PRIMARY KEY);
      CREATE TABLE settlement.bank_statement_entries (record_id int NOT NULL PRIMARY KEY);
      CREATE TABLE settlement.bank_acknowledgements (record_id int NOT NULL PRIMARY KEY);
      CREATE TABLE settlement.settlements (record_id int NOT NULL PRIMARY KEY);
      CREATE TABLE ledger.accounts (record_id int NOT NULL PRIMARY KEY);
      CREATE TABLE reconciliation.breaks (record_id int NOT NULL PRIMARY KEY);
      CREATE USER dc10_writer_test WITHOUT LOGIN;
      GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA::payments TO dc10_writer_test;
      GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA::settlement TO dc10_writer_test;
      GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA::ledger TO dc10_writer_test;
      GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA::reconciliation TO dc10_writer_test;
    `);
    const script = readFileSync(join(__dirname, '../runtime/dc10-writer-interlock.mssql.sql'), 'utf8');
    const installation = new sql.Transaction(pool);
    await installation.begin();
    try {
      for (const batch of script.split(/^\s*GO\s*$/mi)) {
        if (batch.trim()) await new sql.Request(installation).batch(batch);
      }
      await installation.commit();
    } catch (error) {
      await installation.rollback();
      throw error;
    }
    await pool.request().batch('GRANT VIEW DEFINITION ON SCHEMA::dc10_control TO dc10_writer_test;');
  }, 60000);

  afterAll(async () => {
    await controllerPool?.close();
    await pool?.close();
    if (created) await admin.request().query('DROP DATABASE executor_test');
    await admin?.close();
  }, 30000);

  const writerCommands = {
    initial: `EXECUTE AS USER = N'dc10_writer_test';
      BEGIN TRY
        INSERT INTO payments.payment_instructions VALUES (1);
        REVERT;
      END TRY
      BEGIN CATCH
        REVERT;
        THROW;
      END CATCH;`,
    truncate: `EXECUTE AS USER = N'dc10_writer_test';
      BEGIN TRY
        TRUNCATE TABLE payments.payment_instructions;
        REVERT;
      END TRY
      BEGIN CATCH
        REVERT;
        THROW;
      END CATCH;`,
    afterFreeze: `EXECUTE AS USER = N'dc10_writer_test';
      BEGIN TRY
        INSERT INTO payments.payment_instructions VALUES (3);
        REVERT;
      END TRY
      BEGIN CATCH
        REVERT;
        THROW;
      END CATCH;`,
  };

  test('installation rejects restricted-user writes and truncate while preserving reads', async () => {
    await expect(pool.request().batch(writerCommands.initial)).rejects.toMatchObject({ number: 51010 });
    await expect(pool.request().batch(writerCommands.truncate)).rejects.toBeDefined();
    const rows = await pool.request().query('SELECT COUNT(*) AS count FROM payments.payment_instructions');
    expect(rows.recordset[0].count).toBe(0);
  });

  test('real permission and trigger checks accept an unprivileged writer and cover all domains', async () => {
    await expect(new Dc10SqlWriterControl(controllerPool, 'executor_test').freeze({ ...freezeInput,
      domains: ['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE'],
    })).resolves.toMatchObject({ frozen: true, writerBypassPermissionsVerified: true, priorWritersDrained: true });
  });

  test('effective ALTER capability is rejected before changing freeze state', async () => {
    await pool.request().query('GRANT ALTER ON OBJECT::payments.payment_instructions TO dc10_writer_test');
    try {
      await expect(new Dc10SqlWriterControl(controllerPool, 'executor_test').freeze(freezeInput)).rejects.toThrow('bypass');
    } finally {
      await pool.request().query('REVOKE ALTER ON OBJECT::payments.payment_instructions FROM dc10_writer_test');
    }
  });

  test('impersonation of another privileged database user is rejected', async () => {
    await pool.request().batch(`CREATE USER dc10_privileged_test WITHOUT LOGIN;
      ALTER ROLE db_owner ADD MEMBER dc10_privileged_test;
      GRANT IMPERSONATE ON USER::dc10_privileged_test TO dc10_writer_test;`);
    try {
      await expect(new Dc10SqlWriterControl(controllerPool, 'executor_test').freeze(freezeInput)).rejects.toThrow('bypass');
    } finally {
      await pool.request().batch(`REVOKE IMPERSONATE ON USER::dc10_privileged_test FROM dc10_writer_test;
        ALTER ROLE db_owner DROP MEMBER dc10_privileged_test;
        DROP USER dc10_privileged_test;`);
    }
  });

  test('freeze drains an open transaction and durably prevents subsequent mutations', async () => {
    await pool.request().query("UPDATE dc10_control.writer_state SET frozen = 0 WHERE domain = N'PAYMENT_LIFECYCLE'");
    const writer = new sql.Transaction(pool);
    await writer.begin();
    let writerOpen = true;
    let freeze: ReturnType<Dc10SqlWriterControl['freeze']> | undefined;
    try {
      await new sql.Request(writer).query('INSERT INTO payments.payment_instructions VALUES (2)');
      freeze = new Dc10SqlWriterControl(controllerPool, 'executor_test').freeze({ ...freezeInput, correlationId: randomUUID() });
      let observed = false;
      for (let attempt = 0; attempt < 200; attempt++) {
        const blocked = await admin.request().query(`SELECT COUNT(*) AS count
          FROM sys.dm_exec_requests r JOIN sys.dm_exec_sessions s ON s.session_id = r.session_id
          WHERE s.program_name = N'dc10-freeze-integration' AND r.wait_type LIKE 'LCK_M_%'`);
        if (blocked.recordset[0].count > 0) { observed = true; break; }
      }
      expect(observed).toBe(true);
      await writer.commit();
      writerOpen = false;
      await expect(freeze).resolves.toMatchObject({ frozen: true, priorWritersDrained: true, settleWindowObserved: false });
      await expect(pool.request().batch(writerCommands.afterFreeze)).rejects.toMatchObject({ number: 51010 });
      const rows = await pool.request().query('SELECT record_id FROM payments.payment_instructions');
      expect(rows.recordset).toEqual([{ record_id: 2 }]);
    } finally {
      if (writerOpen) await writer.rollback();
      await freeze;
    }
  }, 30000);

  test('observes sixty real seconds while protecting the freeze marker from concurrent changes', async () => {
    const controller = new Dc10SqlWriterControl(controllerPool, 'executor_test');
    const freezeReceipt = await controller.freeze({ ...freezeInput, correlationId: randomUUID() });
    const start = performance.now();
    const observation = controller.observeFrozen({ freezeReceipt });
    let observationResolved = false;
    try {
      let protectedState = false;
      for (let attempt = 0; attempt < 200; attempt++) {
        const locks = await admin.request().query(`SELECT COUNT(*) AS count FROM sys.dm_tran_locks locks
          JOIN sys.dm_exec_sessions sessions ON sessions.session_id = locks.request_session_id
          WHERE sessions.program_name = N'dc10-freeze-integration' AND locks.request_status = 'GRANT'
            AND locks.resource_type = 'KEY' AND locks.request_mode = 'S'`);
        if (locks.recordset[0].count > 0) { protectedState = true; break; }
      }
      expect(protectedState).toBe(true);
      await expect(pool.request().query(`SET LOCK_TIMEOUT 1000;
        UPDATE dc10_control.writer_state SET frozen = 0 WHERE domain = N'PAYMENT_LIFECYCLE';`))
        .rejects.toMatchObject({ number: 1222 });
      const outcome = await observation;
      observationResolved = true;
      expect(performance.now() - start).toBeGreaterThanOrEqual(60000);
      expect(outcome).toMatchObject({ settleWindowObserved: true, coveredSqlWritersQuiesced: true,
        coveredSqlInFlightMutations: 0, postgresSourceQuiesced: false });
      expect(outcome.observedSeconds).toBeGreaterThanOrEqual(60);
      const state = await pool.request().query("SELECT frozen FROM dc10_control.writer_state WHERE domain = N'PAYMENT_LIFECYCLE'");
      expect(state.recordset[0].frozen).toBe(true);
    } finally {
      if (!observationResolved) await observation;
    }
  }, 90000);

  test('disabled trigger prevents attestation without losing durable state', async () => {
    await pool.request().query('DISABLE TRIGGER payments.dc10_writer_interlock_payment_instructions ON payments.payment_instructions');
    try {
      await expect(new Dc10SqlWriterControl(controllerPool, 'executor_test').freeze(freezeInput)).rejects.toThrow('coverage');
    } finally {
      await pool.request().query('ENABLE TRIGGER payments.dc10_writer_interlock_payment_instructions ON payments.payment_instructions');
    }
    const state = await pool.request().query("SELECT frozen FROM dc10_control.writer_state WHERE domain = N'PAYMENT_LIFECYCLE'");
    expect(state.recordset[0].frozen).toBe(true);
  });
});
