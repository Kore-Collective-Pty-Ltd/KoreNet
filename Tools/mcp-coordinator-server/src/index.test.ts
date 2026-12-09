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

const TASK_ID_UPPER = 'ABCDEF01-2345-4678-9ABC-DEF012345678';
const PROPOSAL_ID = '11111111-2222-4333-8444-555555555555';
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

describe('coordinator tool surface', () => {
  it('keeps every MCP tool name', async () => {
    const tools = (await client.listTools()).tools.map((t: { name: string }) => t.name).sort();
    expect(tools).toEqual(['coord_claimTask', 'coord_createTask', 'coord_getProposal', 'coord_getTasks', 'coord_listAgents', 'coord_openProposal', 'coord_registerAgent', 'coord_route', 'coord_updateTask', 'coord_vote']);
  });
});

describe('coord_claimTask (atomic claim)', () => {
  it('claims the best capability-matched task with UPDLOCK/READPAST/ROWLOCK + OUTPUT INSERTED in one statement', async () => {
    const claimedAt = new Date('2026-12-01T00:00:00Z');
    mockState.queue.push({ recordset: [{ capabilities: '["build","test"]' }] });
    mockState.queue.push({ recordset: [{ task_id: TASK_ID_UPPER, title: 't1', status: 'claimed', assignee: 'agent-1', claimed_at: claimedAt }] });
    const { isError, body } = await call('coord_claimTask', { agentId: 'agent-1' });
    expect(isError).toBe(false);
    expect(body.claimed).toBe(true);
    expect(body.task).toMatchObject({ task_id: TASK_ID_UPPER.toLowerCase(), status: 'claimed', assignee: 'agent-1' });
    expect(mockState.calls).toHaveLength(2);
    expect(mockState.calls[0]!.text).toContain('[brain_coord_mesh].[agents] WHERE agent_id = @p1');
    const claim = mockState.calls[1]!.text;
    expect(claim).toContain('SELECT TOP (1)');
    expect(claim).toContain('WITH (UPDLOCK, READPAST, ROWLOCK)');
    expect(claim).toContain("WHERE t.status = 'pending'");
    expect(claim).toContain('ORDER BY t.priority DESC, t.created_at ASC');
    expect(claim).toMatch(/UPDATE candidate SET status = 'claimed', assignee = @p1/);
    expect(claim).toContain('OUTPUT INSERTED.task_id, INSERTED.title, INSERTED.status, INSERTED.assignee, INSERTED.claimed_at');
    expect(claim).toContain('OPENJSON(t.required_capabilities)');
    expect(mockState.calls[1]!.params).toEqual({ p1: 'agent-1', p2: '["build","test"]' });
    expect(mockState.tx).toEqual(['begin', 'commit']);
  });

  it('claims a specific task with UPDATE TOP (1) ... WHERE status = pending and reports a lost race as unclaimed', async () => {
    mockState.queue.push({ recordset: [{ capabilities: '[]' }] });
    mockState.queue.push({ recordset: [] });
    const { isError, body } = await call('coord_claimTask', { agentId: 'agent-2', taskId: TASK_ID_UPPER.toLowerCase() });
    expect(isError).toBe(false);
    expect(body).toMatchObject({ claimed: false, reason: 'no matching pending task available' });
    const claim = mockState.calls[1]!.text;
    expect(claim).toMatch(/UPDATE TOP \(1\) \[brain_coord_mesh\]\.\[tasks\] WITH \(UPDLOCK, READPAST, ROWLOCK\)/);
    expect(claim).toContain("WHERE task_id = @p2 AND status = 'pending'");
    expect(claim).toContain('OUTPUT INSERTED.task_id');
  });

  it('fails closed (rollback, isError) for an unregistered agent', async () => {
    mockState.queue.push({ recordset: [] });
    const { isError, body } = await call('coord_claimTask', { agentId: 'ghost' });
    expect(isError).toBe(true);
    expect(body.message).toContain("Agent 'ghost' is not registered");
    expect(body.operation).toBe('coord_claimTask');
    expect(mockState.tx).toEqual(['begin', 'rollback']);
  });
});

describe('coord_vote (quorum)', () => {
  it('locks the proposal, upserts the vote on (proposal_id, agent_id) and decides at quorum', async () => {
    mockState.queue.push({ recordset: [{ options: '["yes","no"]', quorum: 2, status: 'open', deadline: null }] });
    mockState.queue.push({ rowsAffected: [1] });
    mockState.queue.push({ recordset: [{ choice: 'yes', votes: '2', weight: '3' }] });
    mockState.queue.push({ rowsAffected: [1] });
    const { isError, body } = await call('coord_vote', { proposalId: PROPOSAL_ID, agentId: 'a1', choice: 'yes', weight: 2 });
    expect(isError).toBe(false);
    expect(body).toMatchObject({ decided: true, decision: 'yes', totalVoters: 2, tally: [{ choice: 'yes', votes: 2, weight: 3 }] });
    expect(mockState.calls[0]!.text).toContain('WITH (UPDLOCK, HOLDLOCK, ROWLOCK)');
    expect(mockState.calls[1]!.text).toContain('MERGE [brain_coord_mesh].[votes] WITH (HOLDLOCK)');
    expect(mockState.calls[1]!.text).toContain('ON tgt.proposal_id = src.proposal_id AND tgt.agent_id = src.agent_id');
    expect(mockState.calls[3]!.text).toContain("SET status = 'decided', decision = @p2");
    expect(mockState.tx).toEqual(['begin', 'commit']);
  });

  it('rejects a choice that is not an option', async () => {
    mockState.queue.push({ recordset: [{ options: '["yes","no"]', quorum: 2, status: 'open', deadline: null }] });
    const { isError, body } = await call('coord_vote', { proposalId: PROPOSAL_ID, agentId: 'a1', choice: 'maybe' });
    expect(isError).toBe(true);
    expect(body.message).toContain("Invalid choice 'maybe'");
    expect(mockState.tx).toEqual(['begin', 'rollback']);
  });

  it('expires a proposal whose deadline passed', async () => {
    mockState.queue.push({ recordset: [{ options: '["yes","no"]', quorum: 2, status: 'open', deadline: new Date(Date.now() - 1000) }] });
    mockState.queue.push({ rowsAffected: [1] });
    const { body } = await call('coord_vote', { proposalId: PROPOSAL_ID, agentId: 'a1', choice: 'yes' });
    expect(body).toMatchObject({ decided: false, expired: true });
    expect(mockState.calls[1]!.text).toContain("SET status = 'expired'");
  });
});

describe('directory + board', () => {
  it('coord_registerAgent upserts via MERGE and returns capabilities as an array', async () => {
    mockState.queue.push({ recordset: [{ agent_id: 'a1', role: 'worker', capabilities: '["x"]', status: 'online', max_concurrency: 4 }] });
    const { body } = await call('coord_registerAgent', { agentId: 'a1', capabilities: ['x'] });
    expect(body.agent.capabilities).toEqual(['x']);
    expect(mockState.calls[0]!.text).toContain('MERGE [brain_coord_mesh].[agents] WITH (HOLDLOCK)');
    expect(mockState.calls[0]!.text).toContain('OUTPUT INSERTED.agent_id');
    expect(mockState.calls[0]!.params['p3']).toBe('["x"]');
  });

  it('coord_listAgents filters by capability with OPENJSON and limits with TOP', async () => {
    mockState.queue.push({ recordset: [{ agent_id: 'a1', capabilities: '["x"]', active_load: 0 }] });
    const { body } = await call('coord_listAgents', { capability: 'x', status: 'online', limit: 7 });
    expect(body.count).toBe(1);
    expect(mockState.calls[0]!.text).toContain('SELECT TOP (@p3)');
    expect(mockState.calls[0]!.text).toContain('OPENJSON(a.capabilities)');
    expect(mockState.calls[0]!.params).toEqual({ p1: 'x', p2: 'online', p3: 7 });
    expect(mockState.tx).toEqual(['begin', 'rollback']);
  });

  it('coord_openProposal computes the deadline server-side', async () => {
    mockState.queue.push({ recordset: [{ proposal_id: PROPOSAL_ID.toUpperCase(), topic: 't', options: '["a","b"]', quorum: 3, status: 'open' }] });
    const { body } = await call('coord_openProposal', { topic: 't', options: ['a', 'b'], createdBy: 'a1', deadlineSeconds: 60 });
    expect(body.proposal).toMatchObject({ proposal_id: PROPOSAL_ID, options: ['a', 'b'] });
    expect(mockState.calls[0]!.text).toContain('DATEADD(SECOND, CAST(@p6 AS INT), SYSDATETIMEOFFSET())');
  });
});
