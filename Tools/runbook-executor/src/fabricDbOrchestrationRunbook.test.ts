import { Pool } from './sqlFacade';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { ledgerFreezePoolConfig } from './ledgerFreezePersistence';
import { dispatchFabricDbOrchestrationRunbook, FABRIC_DB_ORCHESTRATION_ID } from './fabricDbOrchestrationRunbook';

jest.mock('./sqlFacade', () => ({ Pool: jest.fn() }));
jest.mock('./ledgerFreezePersistence', () => ({ ledgerFreezePoolConfig: jest.fn() }));

const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const correlationId = '8e9f3be2-286c-4c15-86c5-f3741cd724d2';
const request = (mode = 'plan') => ({ tenantId, mode, requiredMigrationIds: ['First', 'Second'],
  executionIntentObject: { runbookId: FABRIC_DB_ORCHESTRATION_ID,
    requestedAction: 'VERIFY_FABRICDB_MIGRATION_HISTORY', verificationOnly: true, movesMoney: false } });

describe('FabricDb governed orchestration', () => {
  test('registration, packaging and dispatch preserve the shared gate', () => {
    const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
    const start = source.indexOf('runbookId: FABRIC_DB_ORCHESTRATION_ID,');
    expect(start).toBeGreaterThan(0);
    const entry = source.slice(start, source.indexOf('\n  },', start));
    for (const field of ['disabledForExecution: false', 'verificationOnly: true',
      'pnrPreflightRequired: true', 'approvalEnvelopeRequired: true', 'eligibleOnlyAfterArming: true'])
      expect(entry).toContain(field);
    expect(source.indexOf('await dispatchFabricDbOrchestrationRunbook(')).toBeGreaterThan(source.indexOf('if (registration?.disabledForExecution)'));
    const spec = `config/runbooks/${FABRIC_DB_ORCHESTRATION_ID}.yaml`;
    expect(readFileSync(resolve(__dirname, '../../../Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8'))
      .toContain(`Copy-RepoPath "${spec}"`);
    expect(readFileSync(resolve(__dirname, '../Dockerfile'), 'utf8')).toContain(`COPY ${spec} ./${spec}`);
    expect(readFileSync(resolve(__dirname, '../../..', spec), 'utf8')).toContain('automaticExecution: false');
  });
  const reportFailure = jest.fn().mockResolvedValue(undefined);
  const query = jest.fn();
  const release = jest.fn();
  const end = jest.fn().mockResolvedValue(undefined);
  const connect = jest.fn();
  const on = jest.fn();
  const dependencies = { env: { EXECUTOR_TENANT_ID: tenantId }, reportFailure };

  beforeEach(() => {
    jest.clearAllMocks();
    reportFailure.mockResolvedValue(undefined);
    (ledgerFreezePoolConfig as jest.Mock).mockReturnValue(
      { options: { encrypt: true, trustServerCertificate: false } });
    connect.mockResolvedValue({ query, release });
    (Pool as unknown as jest.Mock).mockImplementation(() => ({ connect, end, on }));
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('DB_NAME()')) return { rows: [{ database: 'korenet_fabric',
        server: 'korenet-sql-san-prod', isolation_level: 3, tls: true }] };
      if (sql.includes('OBJECT_ID')) return { rows: [{ history: 'history',
        freeze_schema_present: false, freeze_receipt_table_present: false }] };
      if (sql.includes('STRING_SPLIT')) return { rows: [{ MigrationId: 'First' }, { MigrationId: 'Second' }] };
      return { rows: [] };
    });
  });

  test('default plan never connects and never authorizes migration', async () => {
    const { mode, ...parameters } = request();
    const result = await dispatchFabricDbOrchestrationRunbook(parameters, correlationId, dependencies);
    expect(JSON.parse(result.stdoutTail)).toMatchObject({ mode: 'PLAN_ONLY', executionAuthorized: false,
      ledgerFreeze: { automaticExecution: false, readiness: 'NOT_EVALUATED' } });
    expect(Pool).not.toHaveBeenCalled();
  });

  test.each([{ execute: true }, { mode: 'apply' }, { sql: 'DROP TABLE data' },
    { tenantId: '71189107-1fda-4bea-9b91-da7627f8d521' }, { requiredMigrationIds: [] },
    { requiredMigrationIds: ['First', 'First'] }])('rejects invalid or mutating input %p', async extra => {
    await expect(dispatchFabricDbOrchestrationRunbook({ ...request(), ...extra }, correlationId, dependencies)).rejects.toThrow();
    expect(Pool).not.toHaveBeenCalled();
  });

  test('verifies signed IDs with parameterized read-only SQL', async () => {
    const result = await dispatchFabricDbOrchestrationRunbook(request('verify'), correlationId, dependencies);
    expect(result.exitCode).toBe(0);
    expect(query).toHaveBeenCalledWith('BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');
    expect(query).toHaveBeenCalledWith(expect.stringContaining('STRING_SPLIT(@p1'), ['First,Second']);
    expect(JSON.parse(result.stdoutTail)).toMatchObject({ historyVerified: true, freezeSchemaPresent: false,
      ledgerFreeze: { readiness: 'NOT_EVALUATED' } });
    expect(query.mock.calls.some(([sql]) => /^(INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|COMMIT)\b/.test(sql))).toBe(false);
    expect(release).toHaveBeenCalledTimes(1);
    expect(end).toHaveBeenCalledTimes(1);
  });

  test('missing history is not readiness', async () => {
    query.mockResolvedValue({ rows: [] });
    query.mockResolvedValueOnce({ rows: [] }).mockResolvedValueOnce({ rows: [] })
      .mockResolvedValueOnce({ rows: [{ database: 'korenet_fabric',
        server: 'korenet-sql-san-prod', isolation_level: 3, tls: true }] })
      .mockResolvedValueOnce({ rows: [{ history: null, freeze_schema_present: false, freeze_receipt_table_present: false }] });
    const result = await dispatchFabricDbOrchestrationRunbook(request('verify'), correlationId, dependencies);
    expect(result.exitCode).toBe(1);
    expect(JSON.parse(result.stdoutTail).missingMigrationIds).toEqual(['First', 'Second']);
    expect(reportFailure).toHaveBeenCalledWith(expect.objectContaining({ correlationId, tenantId }));
  });

  test('identity failure rolls back and redacts driver errors', async () => {
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('DB_NAME()')) throw new Error('sensitive driver detail');
      return { rows: [] };
    });
    await expect(dispatchFabricDbOrchestrationRunbook(request('verify'), correlationId, dependencies))
      .rejects.toThrow(`FabricDb migration verification unavailable; correlationId=${correlationId}`);
    expect(query).toHaveBeenCalledWith('ROLLBACK');
    expect(reportFailure).toHaveBeenCalled();
    expect(release).toHaveBeenCalled();
    expect(end).toHaveBeenCalled();
  });

  test('requires certificate validation', async () => {
    (ledgerFreezePoolConfig as jest.Mock).mockReturnValue(
      { options: { encrypt: false, trustServerCertificate: true } });
    await expect(dispatchFabricDbOrchestrationRunbook(request('verify'), correlationId, dependencies)).rejects.toThrow();
    expect(Pool).not.toHaveBeenCalled();
    expect(reportFailure).toHaveBeenCalled();
  });

  test.each([
    { database: 'other' }, { server: 'other' }, { isolation_level: 2 }, { tls: false },
  ])('rejects observed target/posture mismatch %p', async override => {
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('DB_NAME()')) return { rows: [{ database: 'korenet_fabric',
        server: 'korenet-sql-san-prod', isolation_level: 3, tls: true, ...override }] };
      return { rows: [] };
    });
    await expect(dispatchFabricDbOrchestrationRunbook(request('verify'), correlationId, dependencies)).rejects.toThrow();
    expect(query.mock.calls.some(([sql]) => sql.includes('STRING_SPLIT'))).toBe(false);
    expect(query).toHaveBeenCalledWith('ROLLBACK');
    expect(reportFailure).toHaveBeenCalledTimes(1);
  });

  test('partial history lists the exact missing ID', async () => {
    const normalQuery = query.getMockImplementation()!;
    query.mockImplementation(async (sql: string, parameters?: unknown[]) =>
      sql.includes('STRING_SPLIT') ? { rows: [{ MigrationId: 'First' }] } : normalQuery(sql, parameters));
    const result = await dispatchFabricDbOrchestrationRunbook(request('verify'), correlationId, dependencies);
    expect(result.status).toBe('FAILED');
    expect(JSON.parse(result.stdoutTail).missingMigrationIds).toEqual(['Second']);
  });

  test('pool error cannot produce a successful verification', async () => {
    const normalQuery = query.getMockImplementation()!;
    query.mockImplementation(async (sql: string, parameters?: unknown[]) => {
      if (sql.includes('STRING_SPLIT')) on.mock.calls[0][1](new Error('pool failed'));
      return normalQuery(sql, parameters);
    });
    await expect(dispatchFabricDbOrchestrationRunbook(request('verify'), correlationId, dependencies)).rejects.toThrow();
    expect(reportFailure).toHaveBeenCalled();
    expect(end).toHaveBeenCalled();
  });

  test('failed rollback discards the connection', async () => {
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('DB_NAME()') || sql === 'ROLLBACK') throw new Error('failure');
      return { rows: [] };
    });
    await expect(dispatchFabricDbOrchestrationRunbook(request('verify'), correlationId, dependencies)).rejects.toThrow();
    expect(release).toHaveBeenCalledWith(true);
    expect(end).toHaveBeenCalled();
  });

  test('unavailable failure audit propagates while releasing resources', async () => {
    reportFailure.mockRejectedValue(new Error('audit unavailable'));
    query.mockRejectedValue(new Error('database unavailable'));
    await expect(dispatchFabricDbOrchestrationRunbook(request('verify'), correlationId, dependencies))
      .rejects.toThrow('audit unavailable');
    expect(release).toHaveBeenCalled();
    expect(end).toHaveBeenCalled();
  });
});