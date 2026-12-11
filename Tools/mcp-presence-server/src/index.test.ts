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

describe('presence tool surface', () => {
  it('keeps every MCP tool name', async () => {
    const tools = (await client.listTools()).tools.map((t: { name: string }) => t.name).sort();
    expect(tools).toEqual(['presence_get', 'presence_heartbeat', 'presence_history', 'presence_recordEnvironment', 'presence_setAttention', 'presence_snapshot']);
  });
});

describe('presence writes', () => {
  it('presence_heartbeat MERGEs presence and appends a HEARTBEAT event in one transaction', async () => {
    mockState.queue.push({ recordset: [{ agent_id: 'a1', state: 'online', activity: 'idle', consciousness: 'aware', mission: 'm' }] });
    mockState.queue.push({ rowsAffected: [1] });
    const { isError, body } = await call('presence_heartbeat', { agentId: 'a1', mission: 'm', context: { x: 1 } });
    expect(isError).toBe(false);
    expect(body.presence).toMatchObject({ agent_id: 'a1', state: 'online' });
    const merge = mockState.calls[0]!.text;
    expect(merge).toContain('MERGE [brain_presence_mesh].[presence] WITH (HOLDLOCK)');
    expect(merge).toContain('mission = COALESCE(src.mission, tgt.mission)');
    expect(merge).toContain('OUTPUT INSERTED.agent_id');
    expect(mockState.calls[0]!.params).toMatchObject({ p1: 'a1', p5: '{"x":1}', p6: 'm' });
    expect(mockState.calls[1]!.text).toContain("INSERT INTO [brain_presence_mesh].[events] (agent_id, event_type, detail, correlation_id, created_at) VALUES (@p1, 'HEARTBEAT'");
    expect(mockState.calls[1]!.params['p2']).toBe('{"state":"online","activity":"idle"}');
    expect(mockState.tx).toEqual(['begin', 'commit']);
  });

  it('presence_setAttention fails closed (rollback) without a presence record', async () => {
    mockState.queue.push({ recordset: [] });
    const { isError, body } = await call('presence_setAttention', { agentId: 'ghost', attentionTarget: 't' });
    expect(isError).toBe(true);
    expect(body.message).toContain('send a heartbeat first');
    expect(mockState.calls).toHaveLength(1);
    expect(mockState.tx).toEqual(['begin', 'rollback']);
  });

  it('presence_recordEnvironment returns the sequence-generated event_id', async () => {
    mockState.queue.push({ recordset: [{ event_id: '42', created_at: new Date('2026-12-01T00:00:00Z') }] });
    const { body } = await call('presence_recordEnvironment', { agentId: 'a1', signal: 'cpu', detail: { load: 0.9 } });
    expect(body).toMatchObject({ eventId: '42', signal: 'cpu' });
    expect(mockState.calls[0]!.text).toContain('OUTPUT INSERTED.event_id, INSERTED.created_at');
    expect(mockState.calls[0]!.params['p2']).toBe('{"signal":"cpu","load":0.9}');
  });
});

describe('presence reads', () => {
  it('presence_get computes staleness server-side and parses context', async () => {
    mockState.queue.push({ recordset: [{ agent_id: 'a1', context: '{"x":1}', seconds_since_beat: 5, stale: false }] });
    const { body } = await call('presence_get', { agentId: 'a1' });
    expect(body).toMatchObject({ found: true, presence: { context: { x: 1 }, seconds_since_beat: 5, stale: false } });
    const text = mockState.calls[0]!.text;
    expect(text).toContain('SELECT TOP (1)');
    expect(text).toContain('DATEDIFF_BIG(MICROSECOND, last_beat_at, SYSUTCDATETIME())');
    expect(text).toContain('AS BIT) AS stale');
    expect(mockState.calls[0]!.params).toEqual({ p1: 'a1', p2: 90 });
  });

  it('presence_snapshot returns per-state aggregates and agent list', async () => {
    mockState.queue.push({ recordset: [{ agent_id: 'a1', state: 'online', stale: true }] });
    mockState.queue.push({ recordset: [{ state: 'online', count: 1, stale_count: 1 }] });
    const { body } = await call('presence_snapshot', { onlyActive: true, limit: 3 });
    expect(body).toMatchObject({ staleThresholdSeconds: 90, agentCount: 1, byState: [{ state: 'online', count: 1, stale_count: 1 }] });
    expect(mockState.calls[0]!.text).toContain("WHERE state <> 'offline'");
    expect(mockState.calls[0]!.text).toContain('SELECT TOP (@p2)');
    expect(mockState.calls[1]!.text).toContain('COUNT(*) AS [count]');
  });

  it('presence_history filters with @pN placeholders and parses detail', async () => {
    mockState.queue.push({ recordset: [{ event_id: '1', detail: '{"signal":"x"}' }] });
    const { body } = await call('presence_history', { agentId: 'a1', eventType: 'ENVIRONMENT', limit: 2 });
    expect(body.events[0].detail).toEqual({ signal: 'x' });
    expect(mockState.calls[0]!.text).toContain('WHERE agent_id = @p1 AND event_type = @p2');
    expect(mockState.calls[0]!.text).toContain('SELECT TOP (@p3)');
  });
});
