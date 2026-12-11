/* eslint-disable @typescript-eslint/no-explicit-any */
import { afterAll, beforeAll, beforeEach, describe, expect, it, jest } from '@jest/globals';

// ---------------------------------------------------------------------------
// mssql mock: records every statement + bound params and replays queued results.
// No database, network or Service Bus access happens in these tests.
// ---------------------------------------------------------------------------
type MockResult = { recordset?: any[]; rowsAffected?: number[] };
const mockState = { calls: [] as Array<{ text: string; params: Record<string, unknown> }>, queue: [] as MockResult[], tx: [] as string[] };

jest.mock('mssql', () => {
  const typeFn = (name: string) => Object.assign(() => ({ name }), { typeName: name });
  class Request {
    private inputs: Record<string, unknown> = {};
    input(name: string, _type: unknown, value: unknown) { this.inputs[name] = value; return this; }
    async query(text: string) {
      mockState.calls.push({ text, params: this.inputs });
      const next = mockState.queue.shift();
      if (!next) throw new Error(`unexpected query: ${text.slice(0, 80)}`);
      return next;
    }
  }
  class Transaction { async begin() { mockState.tx.push('begin'); } async commit() { mockState.tx.push('commit'); } async rollback() { mockState.tx.push('rollback'); } }
  class ConnectionPool { on() { return this; } async connect() { return this; } request() { return new Request(); } }
  return { ConnectionPool, Transaction, Request, MAX: -1, NVarChar: typeFn('NVarChar'), Int: typeFn('Int'), BigInt: typeFn('BigInt'), Float: typeFn('Float'), Bit: typeFn('Bit'), DateTimeOffset: typeFn('DateTimeOffset'), UniqueIdentifier: typeFn('UniqueIdentifier'), ISOLATION_LEVEL: { READ_COMMITTED: 2 } };
});

const INTENT_UPPER = 'ABCDEF01-2345-4678-9ABC-DEF012345678';
let client: any;
let stdoutSpy: { mockRestore(): void };

async function call(name: string, args: Record<string, unknown>): Promise<{ isError: boolean; body: any }> {
  const r = await client.callTool({ name, arguments: args });
  return { isError: Boolean(r.isError), body: JSON.parse(r.content[0].text) };
}

beforeAll(async () => {
  process.env['SQL_CONNECTION_STRING'] = 'Server=tcp:unit.test,1433;Database=UnitDb;Authentication=Active Directory Default';
  delete process.env['SERVICE_BUS_NAMESPACE_FQDN'];
  stdoutSpy = jest.spyOn(process.stdout, 'write').mockImplementation(() => true);
  const { createMcpServer } = await import('./index');
  const { Client } = await import('@modelcontextprotocol/sdk/client/index.js');
  const { InMemoryTransport } = await import('@modelcontextprotocol/sdk/inMemory.js');
  const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
  await createMcpServer().connect(serverTransport);
  client = new Client({ name: 'unit', version: '1.0.0' });
  await client.connect(clientTransport);
});

afterAll(async () => { await client?.close(); stdoutSpy.mockRestore(); });
beforeEach(() => { mockState.calls = []; mockState.queue = []; mockState.tx = []; });

describe('intent tool surface', () => {
  it('keeps every MCP tool name', async () => {
    const tools = (await client.listTools()).tools.map((t: { name: string }) => t.name).sort();
    expect(tools).toEqual(['intent_declare', 'intent_decompose', 'intent_getGoalTree', 'intent_getPreferences', 'intent_list', 'intent_predictNext', 'intent_recordPreference', 'intent_resolve']);
  });
});

describe('intent writes', () => {
  it('intent_declare inserts with OUTPUT INSERTED and returns JSON + lower-case ids', async () => {
    mockState.queue.push({ recordset: [{ intent_id: INTENT_UPPER, subject: 's', goal: 'g', predicted_actions: '["a1"]', confidence: 0.5, status: 'open', parent_id: null }] });
    const { isError, body } = await call('intent_declare', { subject: 's', goal: 'g', predictedActions: ['a1'] });
    expect(isError).toBe(false);
    expect(body.intent).toMatchObject({ intent_id: INTENT_UPPER.toLowerCase(), predicted_actions: ['a1'] });
    expect(mockState.calls[0]!.text).toContain('INSERT INTO [brain_intent_mesh].[intents]');
    expect(mockState.calls[0]!.text).toContain('OUTPUT INSERTED.intent_id');
    expect(mockState.calls[0]!.params).toMatchObject({ p1: 's', p2: 'g', p3: '["a1"]', p4: 0.5, p5: '{}', p6: null });
    expect(mockState.tx).toEqual(['begin', 'commit']);
  });

  it('intent_decompose locks the parent and inserts ordered children in one transaction', async () => {
    mockState.queue.push({ recordset: [{ intent_id: INTENT_UPPER }] });
    mockState.queue.push({ recordset: [{ intent_id: '00000000-0000-4000-8000-000000000001', goal: 'a', status: 'open' }] });
    mockState.queue.push({ recordset: [{ intent_id: '00000000-0000-4000-8000-000000000002', goal: 'b', status: 'open' }] });
    const { body } = await call('intent_decompose', { parentId: INTENT_UPPER.toLowerCase(), subgoals: ['a', 'b'], subject: 's' });
    expect(body.count).toBe(2);
    expect(mockState.calls[0]!.text).toContain('WITH (UPDLOCK, HOLDLOCK, ROWLOCK)');
    expect(mockState.calls[2]!.params['p4']).toBe('{"order":1}');
    expect(mockState.tx).toEqual(['begin', 'commit']);
  });

  it('intent_decompose fails closed when the parent is missing', async () => {
    mockState.queue.push({ recordset: [] });
    const { isError, body } = await call('intent_decompose', { parentId: INTENT_UPPER.toLowerCase(), subgoals: ['a'], subject: 's' });
    expect(isError).toBe(true);
    expect(body.message).toContain('not found');
    expect(mockState.tx).toEqual(['begin', 'rollback']);
  });

  it('intent_recordPreference upserts via MERGE on (subject, pref_key)', async () => {
    mockState.queue.push({ recordset: [{ subject: 's', pref_key: 'k', pref_value: 'v', weight: 2 }] });
    const { body } = await call('intent_recordPreference', { subject: 's', key: 'k', value: 'v', weight: 2 });
    expect(body.preference).toMatchObject({ pref_key: 'k', weight: 2 });
    expect(mockState.calls[0]!.text).toContain('MERGE [brain_intent_mesh].[preferences] WITH (HOLDLOCK)');
    expect(mockState.calls[0]!.text).toContain('ON tgt.subject = src.subject AND tgt.pref_key = src.pref_key');
  });

  it('intent_resolve only resolves open intents', async () => {
    mockState.queue.push({ recordset: [] });
    const { isError, body } = await call('intent_resolve', { intentId: INTENT_UPPER.toLowerCase(), status: 'fulfilled', subject: 's' });
    expect(isError).toBe(true);
    expect(body.message).toContain('not found or not open');
    expect(mockState.calls[0]!.text).toContain("WHERE intent_id = @p1 AND status = 'open'");
  });
});

describe('intent reads', () => {
  it('intent_getGoalTree uses a cycle-safe recursive CTE bounded by MAXRECURSION 16', async () => {
    mockState.queue.push({ recordset: [{ intent_id: INTENT_UPPER, depth: 0, parent_id: null }] });
    const { body } = await call('intent_getGoalTree', { rootId: INTENT_UPPER.toLowerCase(), maxDepth: 4 });
    expect(body).toMatchObject({ nodeCount: 1, tree: [{ intent_id: INTENT_UPPER.toLowerCase(), depth: 0 }] });
    const text = mockState.calls[0]!.text;
    expect(text).not.toMatch(/WITH RECURSIVE/);
    expect(text).toContain('WITH tree AS (');
    expect(text).toContain('CHARINDEX(');
    expect(text).toContain('t.depth < @p2');
    expect(text).toContain('OPTION (MAXRECURSION 16)');
    expect(mockState.calls[0]!.params).toEqual({ p1: INTENT_UPPER.toLowerCase(), p2: 4 });
    expect(mockState.tx).toEqual(['begin', 'rollback']);
  });

  it('intent_predictNext keeps the string-typed scoring shape', async () => {
    mockState.queue.push({ recordset: [{ goal: 'g', occurrences: '3', score: '2.500000', last_seen: '2026-12-01T00:00:00Z' }] });
    mockState.queue.push({ recordset: [{ pref_key: 'k', pref_value: 'v', weight: 1 }] });
    const { body } = await call('intent_predictNext', { subject: 's', topN: 2 });
    expect(body).toMatchObject({ method: 'recency-weighted-frequency', shadowMode: true, predictions: [{ goal: 'g', occurrences: '3', score: '2.500000' }] });
    expect(mockState.calls[0]!.text).toContain('SELECT TOP (@p2) goal');
    expect(mockState.calls[0]!.text).toContain('DATEDIFF_BIG(MICROSECOND, created_at, SYSDATETIMEOFFSET())');
    expect(mockState.calls[1]!.text).toContain('SELECT TOP (20)');
  });

  it('intent_list builds dynamic filters with @pN placeholders', async () => {
    mockState.queue.push({ recordset: [] });
    await call('intent_list', { subject: 's', status: 'open', limit: 9 });
    expect(mockState.calls[0]!.text).toContain('SELECT TOP (@p3)');
    expect(mockState.calls[0]!.text).toContain('WHERE subject = @p1 AND status = @p2');
  });
});
