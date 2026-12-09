import { describe, expect, it } from '@jest/globals';
import sql from 'mssql';
import { assertIdentifier, bindParams, describeError, normalizeRows, parseAdoConnectionString, resolveSqlConfig } from './sqlDb';

const OPTS = { serviceName: 'test-svc', statementTimeoutMs: 1234, poolMax: 3 };

describe('sqlDb connection resolution (mirrors Tools/mcp-sql-server)', () => {
  it('parses ADO.NET connection strings case-insensitively', () => {
    expect(parseAdoConnectionString('Server=tcp:x.database.windows.net,1433;Initial Catalog=Db;Encrypt=True')).toEqual({ server: 'tcp:x.database.windows.net,1433', 'initial catalog': 'Db', encrypt: 'True' });
  });

  it('maps Active Directory Default onto tedious azure-active-directory-default', () => {
    const cfg = resolveSqlConfig('Server=tcp:srv.database.windows.net,1433;Database=KoreNetProd;Authentication=Active Directory Default;Encrypt=True', OPTS);
    expect(cfg.server).toBe('srv.database.windows.net');
    expect(cfg.port).toBe(1433);
    expect(cfg.database).toBe('KoreNetProd');
    expect(cfg.authentication).toEqual({ type: 'azure-active-directory-default', options: {} });
    expect(cfg.options).toMatchObject({ encrypt: true, trustServerCertificate: false, appName: 'test-svc', requestTimeout: 1234 });
    expect(cfg.pool).toMatchObject({ max: 3 });
  });

  it('requires AZURE_TENANT_ID for service-principal auth', () => {
    const prev = process.env['AZURE_TENANT_ID'];
    delete process.env['AZURE_TENANT_ID'];
    expect(() => resolveSqlConfig('Server=s;Database=d;Authentication=Active Directory Service Principal;User Id=a;Password=b', OPTS)).toThrow(/AZURE_TENANT_ID/);
    process.env['AZURE_TENANT_ID'] = 'tenant';
    const cfg = resolveSqlConfig('Server=s;Database=d;Authentication=Active Directory Service Principal;User Id=a;Password=b', OPTS);
    expect(cfg.authentication?.type).toBe('azure-active-directory-service-principal-secret');
    if (prev === undefined) delete process.env['AZURE_TENANT_ID']; else process.env['AZURE_TENANT_ID'] = prev;
  });

  it('passes SQL auth through and rejects strings without Server/Database', () => {
    const cfg = resolveSqlConfig('Server=s,1444;Database=d;User Id=u;Password=p;TrustServerCertificate=True', OPTS);
    expect(cfg).toMatchObject({ server: 's', port: 1444, database: 'd', user: 'u', password: 'p' });
    expect(cfg.options?.trustServerCertificate).toBe(true);
    expect(() => resolveSqlConfig('Database=d', OPTS)).toThrow(/Server\/Database/);
  });
});

describe('sqlDb helpers', () => {
  it('binds params positionally as @p1..@pN with T-SQL types', () => {
    const inputs: Array<[string, unknown, unknown]> = [];
    const fakeRequest = { input: (n: string, t: unknown, v: unknown) => { inputs.push([n, t, v]); return fakeRequest; } } as unknown as sql.Request;
    bindParams(fakeRequest, ['a', 5, 3000000000, 0.5, true, null, undefined]);
    expect(inputs.map((i) => i[0])).toEqual(['p1', 'p2', 'p3', 'p4', 'p5', 'p6', 'p7']);
    expect(inputs[1]![1]).toBe(sql.Int);
    expect(inputs[2]![1]).toBe(sql.BigInt);
    expect(inputs[3]![1]).toBe(sql.Float);
    expect(inputs[4]![1]).toBe(sql.Bit);
    expect(inputs[5]![2]).toBeNull();
    expect(inputs[6]![2]).toBeNull();
  });

  it('lower-cases UNIQUEIDENTIFIER columns and parses JSON columns', () => {
    const rows = normalizeRows(
      [{ id: 'AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE', other: 'AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE', tags: '["x"]', bad: 'not-json', note: '{"a":1}' }],
      { other: { type: sql.UniqueIdentifier } },
      new Set(['tags', 'bad']),
      new Set(['id'])
    );
    expect(rows[0]).toEqual({ id: 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee', other: 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee', tags: ['x'], bad: 'not-json', note: '{"a":1}' });
  });

  it('validates schema identifiers', () => {
    expect(assertIdentifier('schema', 'brain_x')).toBe('brain_x');
    expect(() => assertIdentifier('schema', 'x];DROP')).toThrow(/Invalid schema/);
  });

  it('describes SQL Server errors including the inner chain', () => {
    const inner = Object.assign(new Error('Invalid object name'), { number: 208, state: 1 });
    const outer = Object.assign(new Error('RequestError'), { code: 'EREQUEST', originalError: inner });
    const d = describeError(outer);
    expect(d.message).toBe('RequestError <- caused by: Invalid object name');
    expect(d.detail).toMatchObject({ code: 'EREQUEST', 'cause1.number': 208 });
  });
});
