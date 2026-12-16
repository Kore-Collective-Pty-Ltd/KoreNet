import { createHmac } from 'crypto';
import type { ServiceBusClient } from '@azure/service-bus';
import {
  AgentSelfHeartbeatEmitter,
  decodeLickKey,
  loadConfigFromEnv,
} from './selfHeartbeat.js';

const GRAPH_AGENT_ID = 'ec240c51-f030-4c33-8691-55d7a9dffb0b';

describe('teams-inbound-responder self-heartbeat adapter', () => {
  const originalFetch = global.fetch;

  afterEach(() => {
    global.fetch = originalFetch;
    jest.restoreAllMocks();
  });

  it('resolves the canonical graph-agent identity and per-agent LICK key', () => {
    const perAgent = Buffer.from('graph-agent-key').toString('base64');
    const shared = Buffer.from('shared-key').toString('base64');
    const cfg = loadConfigFromEnv('graph-agent', {
      FLEET_AGENT_KEY: 'graph-agent',
      FLEET_AGENT_ID: GRAPH_AGENT_ID,
      FLEET_AGENT_DISPLAY_NAME: 'Graph Agent',
      LICK_KEY_GRAPH_AGENT: perAgent,
      LICK_HMAC_KEY: shared,
    } as NodeJS.ProcessEnv);

    expect(cfg.identity).toEqual({
      agentKey: 'graph-agent',
      agentId: GRAPH_AGENT_ID,
      displayName: 'Graph Agent',
    });
    expect(cfg.lickKey).toEqual(Buffer.from('graph-agent-key'));
    expect(cfg.lickKeyScope).toBe('agent');
  });

  it('decodes hex, base64 and plain LICK keys', () => {
    expect(decodeLickKey(`0x${Buffer.from('hex-key').toString('hex')}`)).toEqual(Buffer.from('hex-key'));
    expect(decodeLickKey(Buffer.from('base64-key').toString('base64'))).toEqual(Buffer.from('base64-key'));
    expect(decodeLickKey('not base64 !!')).toEqual(Buffer.from('not base64 !!', 'utf8'));
  });

  it('emits the shared contract on HTTP and Service Bus planes', async () => {
    const key = Buffer.from('agent-key').toString('base64');
    const cfg = loadConfigFromEnv('graph-agent', {
      FLEET_AGENT_KEY: 'graph-agent',
      FLEET_AGENT_ID: GRAPH_AGENT_ID,
      LICK_KEY_GRAPH_AGENT: key,
      FLEET_API_BASE_URL: 'http://fastapi:8080',
    } as NodeJS.ProcessEnv);

    const fetchMock = jest.fn().mockResolvedValue({ ok: true, status: 202 });
    global.fetch = fetchMock as unknown as typeof fetch;
    const sendMessages = jest.fn().mockResolvedValue(undefined);
    const sender = { sendMessages };
    const sbClient = {
      createSender: jest.fn().mockReturnValue(sender),
    } as unknown as ServiceBusClient;
    const emitter = new AgentSelfHeartbeatEmitter(cfg, sbClient, () => undefined);

    const result = await emitter.emitOnce();

    expect(result.http).toEqual({ attempted: true, ok: true, status: 202 });
    expect(result.bus).toEqual({ attempted: true, ok: true });

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe(`http://fastapi:8080/api/v1/fleet/agents/${GRAPH_AGENT_ID}/heartbeat`);
    expect(init.method).toBe('POST');
    expect(init.body).toBe('{}');
    const headers = init.headers as Record<string, string>;
    expect(headers['X-Heartbeat-Source']).toBe('self');
    expect(headers['X-Publisher-Agent-Id']).toBe(GRAPH_AGENT_ID);
    const expected = createHmac('sha256', Buffer.from('agent-key'))
      .update(`{}\n${headers['x-lick-ts']}`, 'utf8')
      .digest('hex');
    expect(headers['x-lick-sig']).toBe(expected);
    expect(headers['X-Kore-LICK-Signature']).toBe(expected);
    expect(headers['X-Kore-LICK-Nonce']).toBeTruthy();

    expect(sbClient.createSender).toHaveBeenCalledWith('sentinel-events');
    const message = sendMessages.mock.calls[0][0] as {
      body: string;
      subject: string;
      applicationProperties: Record<string, unknown>;
    };
    expect(message.subject).toBe('agent.heartbeat');
    expect(message.applicationProperties['publisherAgentId']).toBe(GRAPH_AGENT_ID);
    const payload = JSON.parse(message.body) as Record<string, unknown>;
    expect(payload['agentId']).toBe(GRAPH_AGENT_ID);
    expect(payload['publisherAgentId']).toBe(GRAPH_AGENT_ID);
    expect(payload['source']).toBe('self');
    expect(payload['agentKey']).toBe('graph-agent');
  });
});
