const mockState: {
  pools: Array<{ config: unknown; connect: jest.Mock; on: jest.Mock; request: jest.Mock }>;
  transactions: Array<{ begin: jest.Mock; commit: jest.Mock; rollback: jest.Mock }>;
  requests: Array<{ inputs: Array<{ name: string; type: unknown; value: unknown }>; sql?: string }>;
  nextResult: { recordset?: unknown[]; rowsAffected?: number[] } | Error;
} = { pools: [], transactions: [], requests: [], nextResult: { recordset: [], rowsAffected: [0] } };

jest.mock('mssql', () => {
  class ConnectionPool {
    config: unknown;
    connect: jest.Mock;
    on: jest.Mock;
    request: jest.Mock;
    constructor(config: unknown) {
      this.config = config;
      this.connect = jest.fn(async () => this);
      this.on = jest.fn();
      this.request = jest.fn(() => ({ query: jest.fn(async () => ({ recordset: [{ ok: 1 }], rowsAffected: [1] })) }));
      mockState.pools.push(this);
    }
  }
  class Transaction {
    begin = jest.fn(async () => undefined);
    commit = jest.fn(async () => undefined);
    rollback = jest.fn(async () => undefined);
    constructor() {
      mockState.transactions.push(this);
    }
  }
  class Request {
    inputs: Array<{ name: string; type: unknown; value: unknown }> = [];
    sql?: string;
    constructor() {
      mockState.requests.push(this);
    }
    input(name: string, type: unknown, value: unknown) {
      this.inputs.push({ name, type, value });
      return this;
    }
    async query(text: string) {
      this.sql = text;
      if (mockState.nextResult instanceof Error) throw mockState.nextResult;
      return mockState.nextResult;
    }
  }
  const NVarChar = (len: unknown) => ({ t: 'NVarChar', len });
  const api = {
    ConnectionPool, Transaction, Request, MAX: 'MAX', NVarChar,
    Float: 'Float', BigInt: 'BigInt', Int: 'Int', UniqueIdentifier: 'UniqueIdentifier', Bit: 'Bit',
  };
  return { __esModule: true, default: api, ...api };
});

import { P, SqlDb, assertSelectOnly, normalizeRow } from './sqlDb';

const BASE = { serviceName: 'mcp-test', statementTimeoutMs: 15000, poolMax: 5 };
const CS = 'Server=tcp:example.database.windows.net,1433;Database=db;Authentication=Active Directory Default';

beforeEach(() => {
  mockState.pools = [];
  mockState.transactions = [];
  mockState.requests = [];
  mockState.nextResult = { recordset: [], rowsAffected: [0] };
});

describe('SqlDb configuration', () => {
  it('fails closed when not configured', async () => {
    const db = new SqlDb(BASE);
    expect(db.configured()).toBe(false);
    await expect(db.getPool()).rejects.toThrow('Azure SQL is not configured');
    expect(mockState.pools).toHaveLength(0);
  });

  it('uses the connection string when supplied and reuses one pool', async () => {
    const db = new SqlDb({ ...BASE, connectionString: CS });
    expect(db.configured()).toBe(true);
    const [a, b] = await Promise.all([db.getPool(), db.getPool()]);
    expect(a).toBe(b);
    expect(mockState.pools).toHaveLength(1);
    expect(mockState.pools[0]!.config).toMatchObject({ server: 'example.database.windows.net', database: 'db', authentication: { type: 'azure-active-directory-default' } });
  });

  it('falls back to Workload Identity with SQL_SERVER/SQL_DATABASE', async () => {
    const db = new SqlDb({ ...BASE, server: 'example.database.windows.net', database: 'db' });
    expect(db.configured()).toBe(true);
    await db.getPool();
    expect(mockState.pools[0]!.config).toMatchObject({ authentication: { type: 'azure-active-directory-default' }, options: { encrypt: true } });
  });
});

describe('SqlDb.runReadOnly', () => {
  it('binds typed params and always rolls back', async () => {
    mockState.nextResult = { recordset: [{ id: 'A' }], rowsAffected: [1] };
    const db = new SqlDb({ ...BASE, connectionString: CS });
    const res = await db.runReadOnly('SELECT TOP (@n) id FROM [s].[t] WHERE id = @id', { n: P.bigint(5), id: P.uuid('x'), q: P.str('[1,2]') });
    expect(res.rows).toEqual([{ id: 'A' }]);
    expect(res.rowCount).toBe(1);
    const tx = mockState.transactions[0]!;
    expect(tx.begin).toHaveBeenCalled();
    expect(tx.rollback).toHaveBeenCalled();
    expect(tx.commit).not.toHaveBeenCalled();
    expect(mockState.requests[0]!.inputs).toEqual([
      { name: 'n', type: 'BigInt', value: 5 },
      { name: 'id', type: 'UniqueIdentifier', value: 'x' },
      { name: 'q', type: { t: 'NVarChar', len: 'MAX' }, value: '[1,2]' },
    ]);
  });

  it('rejects non-SELECT statements before touching the database', async () => {
    const db = new SqlDb({ ...BASE, connectionString: CS });
    await expect(db.runReadOnly('UPDATE [s].[t] SET a = 1', {})).rejects.toThrow('Only SELECT / WITH');
    await expect(db.runReadOnly('SELECT 1; DELETE FROM x', {})).rejects.toThrow('single read statement');
    expect(mockState.transactions).toHaveLength(0);
  });

  it('rolls back when the query fails', async () => {
    mockState.nextResult = new Error('boom');
    const db = new SqlDb({ ...BASE, connectionString: CS });
    await expect(db.runReadOnly('SELECT 1 AS a', {})).rejects.toThrow('boom');
    expect(mockState.transactions[0]!.rollback).toHaveBeenCalled();
  });
});

describe('SqlDb.runInTransaction', () => {
  it('commits when the unit of work succeeds and reports rowsAffected', async () => {
    mockState.nextResult = { recordset: undefined, rowsAffected: [3] };
    const db = new SqlDb({ ...BASE, connectionString: CS });
    const affected = await db.runInTransaction(async (exec) => (await exec.query('UPDATE [s].[t] SET a = @a', { a: P.float(0.5) })).rowsAffected);
    expect(affected).toBe(3);
    const tx = mockState.transactions[0]!;
    expect(tx.commit).toHaveBeenCalled();
    expect(tx.rollback).not.toHaveBeenCalled();
  });

  it('rolls back and rethrows when the unit of work fails', async () => {
    const db = new SqlDb({ ...BASE, connectionString: CS });
    await expect(db.runInTransaction(async () => { throw new Error('not found'); })).rejects.toThrow('not found');
    const tx = mockState.transactions[0]!;
    expect(tx.commit).not.toHaveBeenCalled();
    expect(tx.rollback).toHaveBeenCalled();
  });

  it('rejects non-finite numeric params', async () => {
    const db = new SqlDb({ ...BASE, connectionString: CS });
    await expect(db.runInTransaction((exec) => exec.query('UPDATE x SET a = @a', { a: P.float(Number.NaN) }))).rejects.toThrow('finite number');
  });
});

describe('helpers', () => {
  it('assertSelectOnly accepts SELECT and WITH', () => {
    expect(assertSelectOnly('  SELECT 1 ;')).toBe('SELECT 1');
    expect(assertSelectOnly('WITH c AS (SELECT 1 AS a) SELECT a FROM c')).toContain('WITH');
  });

  it('normalizeRow lower-cases uuids and parses JSON columns', () => {
    expect(normalizeRow(
      { id: 'ABCDEF00-0000-4000-8000-0000000000AA', tags: '["a","b"]', metadata: '{"k":1}', bad: 'not-json', other: 'X' },
      { uuidFields: ['id'], jsonFields: ['tags', 'metadata', 'bad'] },
    )).toEqual({ id: 'abcdef00-0000-4000-8000-0000000000aa', tags: ['a', 'b'], metadata: { k: 1 }, bad: 'not-json', other: 'X' });
  });

  it('ping issues SELECT 1', async () => {
    const db = new SqlDb({ ...BASE, connectionString: CS });
    await db.ping();
    expect(mockState.pools[0]!.request).toHaveBeenCalled();
  });
});
