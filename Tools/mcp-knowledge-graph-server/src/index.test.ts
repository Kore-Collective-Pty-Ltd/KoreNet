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

const A = 'AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA';
const B = 'BBBBBBBB-BBBB-4BBB-8BBB-BBBBBBBBBBBB';
const C = 'CCCCCCCC-CCCC-4CCC-8CCC-CCCCCCCCCCCC';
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

describe('knowledge-graph tool surface', () => {
  it('keeps every MCP tool name', async () => {
    const tools = (await client.listTools()).tools.map((t: { name: string }) => t.name).sort();
    expect(tools).toEqual(['kg_archiveNode', 'kg_findPath', 'kg_getNode', 'kg_neighbors', 'kg_query', 'kg_relate', 'kg_stats', 'kg_traverse', 'kg_upsertNode']);
  });
});

describe('graph writes', () => {
  it('kg_upsertNode MERGEs on (kind, label) and returns parsed properties + lower-case id', async () => {
    mockState.queue.push({ recordset: [{ node_id: A, kind: 'concept', label: 'x', properties: '{"p":1}', status: 'active' }] });
    const { isError, body } = await call('kg_upsertNode', { kind: 'concept', label: 'x', properties: { p: 1 }, agentId: 'ag' });
    expect(isError).toBe(false);
    expect(body.node).toMatchObject({ node_id: A.toLowerCase(), properties: { p: 1 } });
    const text = mockState.calls[0]!.text;
    expect(text).toContain('MERGE [brain_knowledge_graph].[nodes] WITH (HOLDLOCK)');
    expect(text).toContain('ON tgt.kind = src.kind AND tgt.label = src.label');
    expect(text).toContain("status = 'active'");
    expect(text).toContain('OUTPUT INSERTED.node_id');
  });

  it('kg_relate rejects self-loops before touching the database', async () => {
    const { isError, body } = await call('kg_relate', { fromNode: A.toLowerCase(), toNode: A.toLowerCase(), relType: 'r', agentId: 'ag' });
    expect(isError).toBe(true);
    expect(body.message).toContain('Self-loops are not permitted');
    expect(mockState.calls).toHaveLength(0);
  });

  it('kg_relate MERGEs on (from_node, to_node, rel_type)', async () => {
    mockState.queue.push({ recordset: [{ edge_id: C, from_node: A, to_node: B, rel_type: 'r', weight: 2.5 }] });
    const { body } = await call('kg_relate', { fromNode: A.toLowerCase(), toNode: B.toLowerCase(), relType: 'r', weight: 2.5, agentId: 'ag' });
    expect(body.edge).toMatchObject({ edge_id: C.toLowerCase(), from_node: A.toLowerCase(), to_node: B.toLowerCase(), weight: 2.5 });
    expect(mockState.calls[0]!.text).toContain('ON tgt.from_node = src.from_node AND tgt.to_node = src.to_node AND tgt.rel_type = src.rel_type');
  });

  it('kg_archiveNode is a soft delete (UPDATE status, never DELETE)', async () => {
    mockState.queue.push({ recordset: [{ node_id: A, status: 'archived' }] });
    const { body } = await call('kg_archiveNode', { nodeId: A.toLowerCase(), agentId: 'ag' });
    expect(body.node).toEqual({ node_id: A.toLowerCase(), status: 'archived' });
    const text = mockState.calls[0]!.text;
    expect(text).toContain("SET status = 'archived'");
    expect(text).toContain("WHERE node_id = @p1 AND status = 'active'");
    expect(text).not.toMatch(/\bDELETE\b/i);
  });

  it('kg_archiveNode fails closed when the node is missing or already archived', async () => {
    mockState.queue.push({ recordset: [] });
    const { isError } = await call('kg_archiveNode', { nodeId: A.toLowerCase(), agentId: 'ag' });
    expect(isError).toBe(true);
    // As before the port, the zero-row check runs after the (no-op) UPDATE commits.
    expect(mockState.tx).toEqual(['begin', 'commit']);
  });
});

describe('graph traversal', () => {
  it('kg_traverse uses a cycle-safe recursive CTE with MAXRECURSION 12 and returns uuid[]-shaped paths', async () => {
    mockState.queue.push({ recordset: [
      { node_id: A, kind: 'k', label: 'a', depth: 0, path: `/${A}/` },
      { node_id: B, kind: 'k', label: 'b', depth: 1, path: `/${A}/${B}/` },
    ] });
    const { body } = await call('kg_traverse', { startNode: A.toLowerCase(), maxDepth: 3, relType: 'r', limit: 10 });
    expect(body.reached[1]).toMatchObject({ node_id: B.toLowerCase(), depth: 1, path: [A.toLowerCase(), B.toLowerCase()] });
    const text = mockState.calls[0]!.text;
    expect(text).not.toMatch(/WITH RECURSIVE/);
    expect(text).toContain('WITH walk AS (');
    expect(text).toContain("n2.status = 'active'");
    expect(text).toContain('w.depth < @p2');
    expect(text).toContain('AND e.rel_type = @p3');
    expect(text).toContain('SELECT TOP (@p4)');
    expect(text).toContain('OPTION (MAXRECURSION 12)');
    expect(mockState.calls[0]!.params).toEqual({ p1: A.toLowerCase(), p2: 3, p3: 'r', p4: 10 });
  });

  it('kg_findPath returns the shortest path as an array', async () => {
    mockState.queue.push({ recordset: [{ path: `/${A}/${C}/${B}/`, depth: 2 }] });
    const { body } = await call('kg_findPath', { startNode: A.toLowerCase(), endNode: B.toLowerCase() });
    expect(body).toMatchObject({ found: true, hops: 2, path: [A.toLowerCase(), C.toLowerCase(), B.toLowerCase()] });
    const text = mockState.calls[0]!.text;
    expect(text).toContain('SELECT TOP (1) path, depth FROM walk WHERE node_id = CAST(@p2 AS UNIQUEIDENTIFIER) ORDER BY depth ASC');
    expect(text).toContain('OPTION (MAXRECURSION 12)');
    expect(text).toContain('w.depth < @p3');
  });

  it('kg_findPath reports not found with null path/hops', async () => {
    mockState.queue.push({ recordset: [] });
    const { body } = await call('kg_findPath', { startNode: A.toLowerCase(), endNode: B.toLowerCase() });
    expect(body).toMatchObject({ found: false, path: null, hops: null });
  });

  it('kg_neighbors uses TOP and the direction clause', async () => {
    mockState.queue.push({ recordset: [{ edge_id: C, neighbor_id: B }] });
    const { body } = await call('kg_neighbors', { nodeId: A.toLowerCase(), direction: 'out', limit: 5 });
    expect(body.neighbors[0].neighbor_id).toBe(B.toLowerCase());
    expect(mockState.calls[0]!.text).toContain('SELECT TOP (@p2)');
    expect(mockState.calls[0]!.text).toContain('WHERE e.from_node = @p1');
  });
});

describe('kg_query (jsonb containment port)', () => {
  it('matches scalar properties in SQL via OPENJSON and limits with TOP', async () => {
    mockState.queue.push({ recordset: [{ node_id: A, properties: '{"tier":"gold","n":3,"ok":true}' }] });
    const { body } = await call('kg_query', { kind: 'k', labelPrefix: 'ab[c', propertyContains: { tier: 'gold', n: 3, ok: true }, limit: 4 });
    expect(body.count).toBe(1);
    const { text, params } = mockState.calls[0]!;
    expect(text).toContain("status = 'active'");
    expect(text).toContain('label LIKE @p2');
    expect(params['p2']).toBe('ab[[]c%');
    expect(text).toContain('OPENJSON(properties)');
    expect(text).toContain("j.[type] = 3 AND j.[value] = 'true'");
    expect(text).toContain('SELECT TOP (@p8)');
    expect(params).toMatchObject({ p1: 'k', p3: 'tier', p4: 'gold', p5: 'n', p6: 3, p7: 'ok', p8: 4 });
  });

  it('applies nested containment in-process and caps results after filtering', async () => {
    mockState.queue.push({ recordset: [
      { node_id: A, properties: '{"tags":["x","y"],"meta":{"a":1,"b":2}}' },
      { node_id: B, properties: '{"tags":["z"],"meta":{"a":1}}' },
      { node_id: C, properties: '{"tags":["y","x"],"meta":{"a":1}}' },
    ] });
    const { body } = await call('kg_query', { propertyContains: { tags: ['x'], meta: { a: 1 } }, limit: 1 });
    expect(body.nodes.map((n: { node_id: string }) => n.node_id)).toEqual([A.toLowerCase()]);
    expect(mockState.calls[0]!.text).not.toContain('TOP (');
  });

  it('jsonContains follows PostgreSQL @> semantics', async () => {
    const { jsonContains } = await import('./index');
    expect(jsonContains({ a: [1, 2, { b: 3 }] }, { a: [{ b: 3 }] })).toBe(true);
    expect(jsonContains({ a: { b: 1 } }, { a: { b: 2 } })).toBe(false);
    expect(jsonContains({ a: null }, { a: null })).toBe(true);
    expect(jsonContains([1, 2], [2, 2])).toBe(true);
    expect(jsonContains({ a: 1 }, { b: 1 })).toBe(false);
  });
});

describe('kg_stats', () => {
  it('aggregates counts with bracketed [count] aliases', async () => {
    mockState.queue.push({ recordset: [{ kind: 'k', status: 'active', count: 2 }] });
    mockState.queue.push({ recordset: [{ rel_type: 'r', count: 5 }] });
    const { body } = await call('kg_stats', {});
    expect(body).toMatchObject({ nodesByKind: [{ kind: 'k', count: 2 }], edgesByType: [{ rel_type: 'r', count: 5 }] });
    expect(mockState.calls[1]!.text).toContain('ORDER BY [count] DESC');
  });
});
