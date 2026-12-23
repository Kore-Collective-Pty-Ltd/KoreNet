import { describe, expect, it, jest } from '@jest/globals';
import type { McpCallOptions } from './mcpClient';
import { assertReadOnlySql, buildSqlQueryArgs, sqlReadViaMcp, SQL_MCP_QUERY_TOOL } from './sqlRead';

const CORR = '3f2b8c1e-6a4d-4e2f-9b7a-1c2d3e4f5a6b';
const URL = 'http://mcp-sql.korenet-copilot.svc.cluster.local:8080/mcp';

describe('assertReadOnlySql', () => {
  it.each([
    'SELECT TOP (10) id FROM dbo.vault_balances',
    'WITH x AS (SELECT 1 AS a) SELECT a FROM x',
    '(SELECT 1)',
    'SELECT 1;',
  ])('accepts read-only query: %s', (q) => {
    expect(() => assertReadOnlySql(q)).not.toThrow();
  });

  it.each([
    ['', /sql is required/],
    ['SELECT 1; DROP TABLE t', /single statement/],
    ['UPDATE dbo.t SET a = 1', /Only SELECT/],
    ['EXEC sp_who', /Only SELECT/],
    ['SELECT * INTO dbo.copy FROM dbo.t', /forbidden/],
    ['SELECT * FROM OPENROWSET(BULK \'x\', SINGLE_CLOB) AS r', /forbidden/],
    ['WITH d AS (SELECT 1 AS a) DELETE FROM d', /forbidden/],
    ['SELECT 1 WAITFOR DELAY \'00:00:05\'', /forbidden/],
  ])('rejects %s', (q, msg) => {
    expect(() => assertReadOnlySql(q)).toThrow(msg);
  });
});

describe('buildSqlQueryArgs', () => {
  it('produces the sql-mcp sql.query argument shape', () => {
    expect(buildSqlQueryArgs('SELECT 1;', ['a', 1, true, null], 25, CORR)).toEqual({
      sql: 'SELECT 1',
      params: ['a', 1, true, null],
      maxRows: 25,
      correlationId: CORR,
    });
  });

  it('omits a non-UUID correlationId (sql-mcp requires UUID) instead of failing the call', () => {
    expect(buildSqlQueryArgs('SELECT 1', [], 1, 'not-a-uuid')).not.toHaveProperty('correlationId');
  });

  it.each([0, 5001, 1.5])('rejects out-of-range maxRows %p', (n) => {
    expect(() => buildSqlQueryArgs('SELECT 1', [], n, CORR)).toThrow(/maxRows/);
  });
});

describe('sqlReadViaMcp', () => {
  it('fails closed when SQL_MCP_URL is not configured', async () => {
    const call = jest.fn<(o: McpCallOptions) => Promise<unknown>>();
    await expect(
      sqlReadViaMcp({ sqlMcpUrl: undefined, sql: 'SELECT 1', params: [], maxRows: 1, correlationId: CORR, timeoutMs: 1000 }, call),
    ).rejects.toThrow(/fail-closed/);
    expect(call).not.toHaveBeenCalled();
  });

  it('never forwards a mutation to sql-mcp', async () => {
    const call = jest.fn<(o: McpCallOptions) => Promise<unknown>>();
    await expect(
      sqlReadViaMcp({ sqlMcpUrl: URL, sql: 'DELETE FROM dbo.t', params: [], maxRows: 1, correlationId: CORR, timeoutMs: 1000 }, call),
    ).rejects.toThrow(/Only SELECT/);
    expect(call).not.toHaveBeenCalled();
  });

  it('calls sql-mcp sql_query and passes exact decimal strings through untouched', async () => {
    const payload = { correlationId: CORR, rows: [{ balance: '12345678901234567.89' }], rowCount: 1, fields: ['balance'], truncated: false };
    const call = jest.fn<(o: McpCallOptions) => Promise<unknown>>().mockResolvedValue(payload);
    const out = await sqlReadViaMcp(
      { sqlMcpUrl: URL, sql: 'SELECT CAST(balance AS NVARCHAR(64)) AS balance FROM dbo.vault_balances WHERE id = @p1', params: ['v1'], maxRows: 10, correlationId: CORR, timeoutMs: 2000 },
      call,
    );
    expect(out).toBe(payload);
    expect(call).toHaveBeenCalledTimes(1);
    const opts = call.mock.calls[0]?.[0] as McpCallOptions;
    expect(opts.baseUrl).toBe(URL);
    expect(opts.toolName).toBe(SQL_MCP_QUERY_TOOL);
    expect(SQL_MCP_QUERY_TOOL).toBe('sql_query');
    expect(opts.correlationId).toBe(CORR);
    expect(opts.timeoutMs).toBe(2000);
    expect(opts.args).toMatchObject({ params: ['v1'], maxRows: 10, correlationId: CORR });
  });
});
