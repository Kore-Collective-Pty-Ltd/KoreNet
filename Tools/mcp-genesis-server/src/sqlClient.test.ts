/* eslint-disable @typescript-eslint/no-explicit-any */
// Unit tests for the Azure SQL helper. mssql is fully mocked — no network, no database.
jest.mock('mssql', () => {
  const state: {
    handler: (text: string, inputs: any[]) => any;
    transactions: any[];
    requests: any[];
  } = { handler: () => ({ recordsets: [[]], recordset: [], rowsAffected: [0] }), transactions: [], requests: [] };
  class Transaction {
    begin = jest.fn(async () => undefined);
    commit = jest.fn(async () => undefined);
    rollback = jest.fn(async () => undefined);
    constructor(public pool: unknown) { state.transactions.push(this); }
  }
  class Request {
    inputs: { name: string; type: unknown; value: unknown }[] = [];
    texts: string[] = [];
    constructor(public parent: unknown) { state.requests.push(this); }
    input(name: string, type: unknown, value: unknown) { this.inputs.push({ name, type, value }); return this; }
    query = jest.fn(async (text: string) => { this.texts.push(text); return state.handler(text, this.inputs); });
  }
  const NVarChar = (length: unknown) => ({ type: 'NVarChar', length });
  return {
    __esModule: true,
    default: { NVarChar, MAX: 'MAX', BigInt: 'BigInt', Float: 'Float', Bit: 'Bit', DateTime2: 'DateTime2', Transaction, Request, __state: state },
  };
});

import sql from 'mssql';
import {
  bindParams, executeOn, normalizeRow, parseAdoConnectionString, resolveSqlConfig, sqlConfigured, toTsql, withReadOnly, withTransaction,
} from './sqlClient';
import type { SqlSettings } from './sqlClient';

const mockState = (sql as any).__state as { handler: (text: string, inputs: any[]) => any; transactions: any[]; requests: any[] };
const base: SqlSettings = { port: 1433, appName: 'unit-test', requestTimeoutMs: 1234, poolMax: 3 };

beforeEach(() => {
  mockState.transactions.length = 0;
  mockState.requests.length = 0;
  mockState.handler = () => ({ recordsets: [[]], recordset: [], rowsAffected: [0] });
});

describe('connection configuration', () => {
  it('is configured by a connection string or by server+database (Workload Identity)', () => {
    expect(sqlConfigured({})).toBe(false);
    expect(sqlConfigured({ connectionString: 'Server=x;Database=y' })).toBe(true);
    expect(sqlConfigured({ server: 'x.database.windows.net' })).toBe(false);
    expect(sqlConfigured({ server: 'x.database.windows.net', database: 'KoreNetProd' })).toBe(true);
  });

  it('parses ADO.NET keys case-insensitively', () => {
    expect(parseAdoConnectionString('Server=tcp:a,1433; Initial Catalog=db ;Encrypt=True')).toEqual({ server: 'tcp:a,1433', 'initial catalog': 'db', encrypt: 'True' });
  });

  it('maps Active Directory Default onto tedious azure-active-directory-default', () => {
    const cfg = resolveSqlConfig({ ...base, connectionString: 'Server=tcp:sql.example.net,1444;Database=KoreNetProd;Authentication=Active Directory Default;Encrypt=True' });
    expect(cfg.server).toBe('sql.example.net');
    expect(cfg.port).toBe(1444);
    expect(cfg.database).toBe('KoreNetProd');
    expect(cfg.authentication).toEqual({ type: 'azure-active-directory-default', options: {} });
    expect(cfg.options).toMatchObject({ encrypt: true, trustServerCertificate: false, appName: 'unit-test', requestTimeout: 1234 });
    expect(cfg.pool).toMatchObject({ max: 3 });
  });

  it('requires a tenant for service-principal auth', () => {
    expect(() => resolveSqlConfig({ ...base, connectionString: 'Server=s;Database=d;Authentication=Active Directory Service Principal;User Id=app' }))
      .toThrow(/AZURE_TENANT_ID/);
    const cfg = resolveSqlConfig({ ...base, tenantId: 't', connectionString: 'Server=s;Database=d;Authentication=Active Directory Service Principal;User Id=app' });
    expect((cfg.authentication as any).type).toBe('azure-active-directory-service-principal-secret');
  });

  it('uses Workload Identity (never a static access token) when only SQL_SERVER/SQL_DATABASE are set', () => {
    const cfg = resolveSqlConfig({ ...base, server: 'sql.example.net', database: 'KoreNetProd' });
    expect(cfg.authentication).toEqual({ type: 'azure-active-directory-default', options: {} });
    expect(JSON.stringify(cfg)).not.toMatch(/access-token/);
  });

  it('fails closed when nothing is configured or Server/Database is missing', () => {
    expect(() => resolveSqlConfig(base)).toThrow(/not configured/);
    expect(() => resolveSqlConfig({ ...base, connectionString: 'Encrypt=True' })).toThrow(/missing Server\/Database/);
  });
});

describe('parameter binding', () => {
  it('rewrites legacy $n placeholders to @pn', () => {
    expect(toTsql('SELECT TOP ($2) * FROM t WHERE a = $1 AND b = $10')).toBe('SELECT TOP (@p2) * FROM t WHERE a = @p1 AND b = @p10');
  });

  it('binds strings (incl. exact decimals) as NVARCHAR, never as JS numbers', () => {
    const req = new (sql as any).Request(null);
    bindParams(req, ['123.450000000000000001', 7, 0.5, true, null, 'x'.repeat(4001), 10n]);
    const byName = Object.fromEntries(req.inputs.map((i: any) => [i.name, i]));
    expect(byName.p1).toEqual({ name: 'p1', type: { type: 'NVarChar', length: 4000 }, value: '123.450000000000000001' });
    expect(byName.p2.type).toBe('BigInt');
    expect(byName.p3.type).toBe('Float');
    expect(byName.p4.type).toBe('Bit');
    expect(byName.p5.value).toBeNull();
    expect(byName.p6.type).toEqual({ type: 'NVarChar', length: 'MAX' });
    expect(byName.p7).toMatchObject({ type: 'BigInt', value: '10' });
  });

  it('rejects non-finite numbers', () => {
    const req = new (sql as any).Request(null);
    expect(() => bindParams(req, [Number.NaN])).toThrow(/finite/);
  });

  it('returns the LAST result set of a batch', async () => {
    mockState.handler = () => ({ recordsets: [[{ a: 1 }], [{ b: 2 }, { b: 3 }]], recordset: [{ a: 1 }], rowsAffected: [1, 0, 2] });
    const r = await executeOn(new (sql as any).Request(null), 'SELECT 1; SELECT 2', []);
    expect(r).toEqual({ rows: [{ b: 2 }, { b: 3 }], rowCount: 2, rowsAffected: 3 });
  });
});

describe('transactions', () => {
  it('withReadOnly always rolls back, even on success', async () => {
    mockState.handler = () => ({ recordsets: [[{ ok: 1 }]], rowsAffected: [1] });
    const out = await withReadOnly({} as any, (q) => q('SELECT $1 AS ok', [1]));
    expect(out.rows).toEqual([{ ok: 1 }]);
    const tx = mockState.transactions[0];
    expect(tx.begin).toHaveBeenCalled();
    expect(tx.rollback).toHaveBeenCalled();
    expect(tx.commit).not.toHaveBeenCalled();
    expect(mockState.requests[0].texts[0]).toBe('SELECT @p1 AS ok');
  });

  it('withTransaction commits on success and rolls back on error', async () => {
    await withTransaction({} as any, (q) => q('INSERT INTO t VALUES ($1)', ['a']));
    expect(mockState.transactions[0].commit).toHaveBeenCalled();
    mockState.handler = () => { throw new Error('boom'); };
    await expect(withTransaction({} as any, (q) => q('INSERT INTO t VALUES ($1)', ['a']))).rejects.toThrow('boom');
    expect(mockState.transactions[1].rollback).toHaveBeenCalled();
    expect(mockState.transactions[1].commit).not.toHaveBeenCalled();
  });
});

describe('row normalisation (pg output shape)', () => {
  it('lower-cases uuids and parses JSON documents', () => {
    const row = normalizeRow({ id: 'A1B2C3D4-0000-4000-8000-00000000000F', doc: '{"k":[1,"2"]}', n: '42' }, { uuid: ['id'], json: ['doc'] });
    expect(row).toEqual({ id: 'a1b2c3d4-0000-4000-8000-00000000000f', doc: { k: [1, '2'] }, n: '42' });
  });

  it('fails closed on corrupt JSON', () => {
    expect(() => normalizeRow({ doc: '{nope' }, { json: ['doc'] })).toThrow(/valid JSON/);
  });
});
