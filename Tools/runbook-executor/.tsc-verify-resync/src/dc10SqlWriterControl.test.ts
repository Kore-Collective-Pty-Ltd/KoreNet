import sql from 'mssql';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { DC10_SQL_TABLES, Dc10SqlWriterControl, dc10SqlTriggerDefinition, Dc10ObservationRuntime } from './dc10SqlWriterControl';

jest.mock('mssql', () => {
  const query = jest.fn();
  const input = jest.fn().mockReturnThis();
  const begin = jest.fn();
  const commit = jest.fn();
  const rollback = jest.fn();
  return { __esModule: true, default: {
    Transaction: jest.fn(() => ({ begin, commit, rollback })),
    Request: jest.fn(() => ({ query, input })),
    ISOLATION_LEVEL: { SERIALIZABLE: 4 }, NVarChar: jest.fn(() => 'nvarchar'), UniqueIdentifier: 'uuid',
  }, query, input, begin, commit, rollback };
});
const mocks = jest.requireMock('mssql') as {
  query: jest.Mock; input: jest.Mock; begin: jest.Mock; commit: jest.Mock; rollback: jest.Mock;
};
const correlationId = '22222222-2222-4222-8222-222222222222';
const freezeInput = { domains: ['PAYMENT_LIFECYCLE'], correlationId, writerPrincipals: ['test-writer'] };
function fixture(change: Record<string, unknown> = {}, permissionChange: Record<string, unknown> = {},
  observation?: Dc10ObservationRuntime) {
  jest.clearAllMocks();
  mocks.begin.mockResolvedValue(undefined);
  mocks.commit.mockResolvedValue(undefined);
  mocks.rollback.mockResolvedValue(undefined);
  mocks.query.mockImplementation(async (query: string) => {
    if (query.includes('EXECUTE AS USER')) return { recordset: [{ effective_user: 'test-writer',
      table_alter: 0, table_control: 0, database_control: 0, impersonate_users: 0,
      control_schema_alter: 0, control_schema_control: 0, state_insert: 0, state_update: 0,
      state_delete: 0, state_alter: 0, state_control: 0, ...permissionChange }] };
    if (query.includes('DB_NAME()')) return { recordset: [{ database_name: 'executor_test' }] };
    if (query.includes('FROM sys.triggers')) return { recordset: DC10_SQL_TABLES.map(target => ({
      schema_name: target.schema, table_name: target.table, trigger_name: `dc10_writer_interlock_${target.table}`,
      is_disabled: false, is_instead_of_trigger: false, is_not_for_replication: false,
      event_count: 3, definition: dc10SqlTriggerDefinition(target), ...change,
    })) };
    if (query.includes('UPDATE dc10_control')) return { recordset: [{ domain: 'PAYMENT_LIFECYCLE', generation: '2' }] };
    if (query.includes('FROM dc10_control.writer_state')) return { recordset: [{
      domain: 'PAYMENT_LIFECYCLE', frozen: true, generation: '2', correlation_id: correlationId,
    }] };
    return { recordset: [] };
  });
  const pool = { connected: true, connect: jest.fn() };
  return new Dc10SqlWriterControl(pool as unknown as sql.ConnectionPool, 'executor_test', observation);
}
test('SQL freeze uses serializable locks and parameterized state updates', async () => {
  const controller = fixture();
  await expect(controller.freeze(freezeInput)).resolves.toMatchObject({
    provider: 'sqlserver', frozen: true, priorWritersDrained: true, settleWindowObserved: false,
    writerBypassPermissionsVerified: true,
  });
  expect(mocks.begin).toHaveBeenCalledWith(4);
  expect(mocks.input).toHaveBeenCalledWith('correlationId', 'uuid', correlationId);
  const queries = mocks.query.mock.calls.map(([query]) => query as string);
  expect(queries.findIndex(query => query.includes('TABLOCK, HOLDLOCK')))
    .toBeLessThan(queries.findIndex(query => query.includes('FROM sys.triggers')));
  expect(mocks.commit).toHaveBeenCalledTimes(1);
  expect(mocks.rollback).not.toHaveBeenCalled();
});
test.each([{ is_disabled: true }, { is_not_for_replication: true }, { event_count: 2 },
  { definition: 'CREATE TRIGGER bypass AS SELECT 1' }])('rejects unsafe SQL trigger coverage: %j', async change => {
  const controller = fixture(change);
  await expect(controller.freeze(freezeInput)).rejects.toThrow('coverage');
  expect(mocks.commit).not.toHaveBeenCalled();
  expect(mocks.rollback).toHaveBeenCalledTimes(1);
});
test('duplicate domains are rejected before SQL operations', async () => {
  const controller = fixture();
  await expect(controller.freeze({ ...freezeInput, domains: ['PAYMENT_LIFECYCLE', 'PAYMENT_LIFECYCLE'] })).rejects.toThrow('Duplicate');
  expect(mocks.begin).not.toHaveBeenCalled();
});
test('uncertain commit never produces a successful freeze receipt or retries', async () => {
  const controller = fixture();
  mocks.commit.mockRejectedValueOnce(new Error('connection lost'));
  await expect(controller.freeze(freezeInput)).rejects.toThrow('outcome unknown');
  expect(mocks.commit).toHaveBeenCalledTimes(1);
});

test('SQL installation binds the exact verified triggers to all seven target tables', () => {
  const script = readFileSync(join(__dirname, '../runtime/dc10-writer-interlock.mssql.sql'), 'utf8').replace(/\r\n/g, '\n');
  for (const target of DC10_SQL_TABLES) expect(script).toContain(dc10SqlTriggerDefinition(target));
  expect(script.match(/CREATE OR ALTER TRIGGER/g)).toHaveLength(7);
  expect(script).toContain('frozen bit NOT NULL DEFAULT 1');
  expect(script.trim().endsWith('COMMIT TRANSACTION;')).toBe(true);
});

test('accepts SQL Server keyword padding without relaxing the trigger body', async () => {
  const controller = fixture();
  const original = mocks.query.getMockImplementation()!;
  mocks.query.mockImplementation(async query => {
    const result = await original(query);
    if (query.includes('FROM sys.triggers')) {
      result.recordset = result.recordset.map((row: Record<string, unknown>) => ({
        ...row, definition: String(row.definition).replace('CREATE OR ALTER TRIGGER', 'CREATE   TRIGGER'),
      }));
    }
    return result;
  });
  await expect(controller.freeze(freezeInput)).resolves.toMatchObject({ frozen: true });
});

test.each(['table_alter', 'table_control', 'database_control', 'impersonate_users',
  'control_schema_alter', 'control_schema_control', 'state_insert', 'state_update',
  'state_delete', 'state_alter', 'state_control'])('rejects writer bypass permission %s', async permission => {
  const controller = fixture({}, { [permission]: 1 });
  await expect(controller.freeze(freezeInput)).rejects.toThrow('bypass');
  expect(mocks.commit).not.toHaveBeenCalled();
  expect(mocks.rollback).toHaveBeenCalledTimes(1);
  expect(mocks.query.mock.calls.some(([query]) => query.includes('UPDATE dc10_control'))).toBe(false);
});

test.each([{ effective_user: 'dbo' }, { effective_user: 'wrong' }, { table_alter: null }])(
  'rejects privileged, mismatched or unverifiable writer identity: %j', async permissions => {
    await expect(fixture({}, permissions).freeze(freezeInput)).rejects.toThrow('verified');
  },
);

test('requires a unique nonempty writer inventory before opening a SQL transaction', async () => {
  const controller = fixture();
  await expect(controller.freeze({ ...freezeInput, writerPrincipals: [] })).rejects.toThrow();
  await expect(controller.freeze({ ...freezeInput, writerPrincipals: ['writer', 'WRITER'] })).rejects.toThrow('Duplicate');
  expect(mocks.begin).not.toHaveBeenCalled();
});

test('writer names and protected object names are passed as parameters, with impersonation reverted', async () => {
  await fixture().freeze(freezeInput);
  expect(mocks.input).toHaveBeenCalledWith('writerPrincipal', 'nvarchar', 'test-writer');
  expect(mocks.input).toHaveBeenCalledWith('protectedTable', 'nvarchar', 'payments.payment_instructions');
  const query = mocks.query.mock.calls.find(([text]) => text.includes('EXECUTE AS USER'))![0];
  expect(query).not.toContain('test-writer');
  expect(query.match(/REVERT;/g)).toHaveLength(2);
});

test('checks other database users using supported per-user impersonation permissions', async () => {
  await fixture().freeze(freezeInput);
  const query = mocks.query.mock.calls.find(([text]) => text.includes('EXECUTE AS USER'))![0];
  expect(query.indexOf('FROM sys.database_principals')).toBeLessThan(query.indexOf('EXECUTE AS USER'));
  expect(query).toContain("'USER', 'IMPERSONATE'");
  expect(query).toContain('users.name <> USER_NAME()');
  expect(query).not.toContain('IMPERSONATE ANY USER');
});

function observationClock() {
  let elapsed = 0;
  return { now: jest.fn(() => elapsed), wait: jest.fn(async (milliseconds: number) => { elapsed += milliseconds; }) };
}

test('observes the whole measured SQL settle window without mutating or claiming source quiescence', async () => {
  const clock = observationClock();
  const controller = fixture({}, {}, clock);
  const freezeReceipt = await controller.freeze(freezeInput);
  mocks.query.mockClear();
  mocks.commit.mockClear();
  const outcome = await controller.observeFrozen({ freezeReceipt });
  expect(outcome).toMatchObject({ observedSeconds: 60, samples: 13, settleWindowObserved: true,
    coveredSqlWritersQuiesced: true, coveredSqlInFlightMutations: 0, postgresSourceQuiesced: false });
  expect(clock.wait).toHaveBeenCalledTimes(12);
  expect(mocks.query.mock.calls.some(([query]) => query.includes('UPDATE dc10_control'))).toBe(false);
  expect(mocks.commit).toHaveBeenCalledTimes(1);
});

test('a stale freeze receipt fails before any observation delay', async () => {
  const clock = observationClock();
  const controller = fixture({}, {}, clock);
  const freezeReceipt = await controller.freeze(freezeInput);
  await expect(controller.observeFrozen({ freezeReceipt: { ...freezeReceipt,
    generations: [{ domain: 'PAYMENT_LIFECYCLE', generation: '3' }] } })).rejects.toThrow('stale');
  expect(clock.wait).not.toHaveBeenCalled();
  expect(mocks.rollback).toHaveBeenCalledTimes(1);
});

test('an early-returning timer cannot substitute for measured elapsed time', async () => {
  const clock = observationClock();
  clock.wait.mockImplementationOnce(async () => undefined);
  const controller = fixture({}, {}, clock);
  const freezeReceipt = await controller.freeze(freezeInput);
  const outcome = await controller.observeFrozen({ freezeReceipt });
  expect(outcome.observedSeconds).toBe(60);
  expect(clock.wait).toHaveBeenCalledTimes(13);
});

test('cancellation rolls back observation without returning success or unfreezing', async () => {
  const abort = new AbortController();
  const clock = observationClock();
  clock.wait.mockImplementation(async () => { abort.abort(); });
  const controller = fixture({}, {}, clock);
  const freezeReceipt = await controller.freeze(freezeInput);
  mocks.commit.mockClear();
  await expect(controller.observeFrozen({ freezeReceipt, signal: abort.signal })).rejects.toThrow();
  expect(mocks.commit).not.toHaveBeenCalled();
  expect(mocks.rollback).toHaveBeenCalledTimes(1);
});

test('a regressing clock cannot prove elapsed observation', async () => {
  const clock = observationClock();
  clock.now.mockReturnValueOnce(100).mockReturnValueOnce(99);
  const controller = fixture({}, {}, clock);
  const freezeReceipt = await controller.freeze(freezeInput);
  await expect(controller.observeFrozen({ freezeReceipt })).rejects.toThrow('regressed');
});

test('shorter observation or duplicate scope is rejected before starting a transaction', async () => {
  const controller = fixture();
  const freezeReceipt = await controller.freeze(freezeInput);
  mocks.begin.mockClear();
  await expect(controller.observeFrozen({ freezeReceipt, minimumSeconds: 59 })).rejects.toThrow();
  await expect(controller.observeFrozen({ freezeReceipt: { ...freezeReceipt,
    domains: ['PAYMENT_LIFECYCLE', 'PAYMENT_LIFECYCLE'] } })).rejects.toThrow('scope');
  expect(mocks.begin).not.toHaveBeenCalled();
});
