/**
 * Fleet agent self-heartbeat emitter for the Teams inbound responder.
 *
 * TypeScript adapter for the shared LIFE contract implemented by
 * services/shared/agent_self_heartbeat.py: the service reports its own fleet
 * identity on both the HTTP ingestion plane and the sentinel-events Service
 * Bus plane. Telemetry failures are logged by the host and never thrown into
 * the responder's message-processing path.
 */

import { createHmac, randomUUID } from 'crypto';
import type { ServiceBusClient, ServiceBusSender } from '@azure/service-bus';

export interface AgentHeartbeatIdentity {
  agentKey: string;
  agentId: string;
  displayName: string;
}

export interface AgentSelfHeartbeatConfig {
  enabled: boolean;
  identity: AgentHeartbeatIdentity;
  apiBaseUrl: string;
  serviceBusTopic: string;
  intervalSeconds: number;
  lickKey?: Buffer;
  lickKeyScope: string;
  errorCount: number;
  currentLoad: number;
}

export interface HeartbeatDeliveryResult {
  agentId: string;
  publisherAgentId: string;
  correlationId: string;
  http: { attempted: boolean; ok: boolean; status?: number; error?: string };
  bus: { attempted: boolean; ok: boolean; error?: string };
}

type LogFn = (message: string, fields: Record<string, unknown>) => void;

function truthy(value: string | undefined, defaultValue = false): boolean {
  if (value === undefined || value.trim() === '') return defaultValue;
  return ['1', 'true', 'yes', 'on'].includes(value.trim().toLowerCase());
}

function firstEnv(env: NodeJS.ProcessEnv, names: string[], defaultValue = ''): string {
  for (const name of names) {
    const value = env[name]?.trim();
    if (value) return value;
  }
  return defaultValue;
}

function agentEnvSuffix(agentKey: string): string {
  return agentKey.toUpperCase().replace(/[^A-Z0-9]+/g, '_').replace(/^_+|_+$/g, '');
}

export function decodeLickKey(raw: string | undefined): Buffer | undefined {
  const value = raw?.trim();
  if (!value) return undefined;
  if (value.startsWith('0x')) {
    try {
      return Buffer.from(value.slice(2), 'hex');
    } catch {
      // Fall through to base64/utf8 handling.
    }
  }
  const base64 = Buffer.from(value, 'base64');
  if (base64.length > 0 && base64.toString('base64').replace(/=+$/, '') === value.replace(/=+$/, '')) {
    return base64;
  }
  return Buffer.from(value, 'utf8');
}

export function resolveIdentity(serviceName: string, env: NodeJS.ProcessEnv): AgentHeartbeatIdentity {
  const agentKey = firstEnv(env, ['FLEET_AGENT_KEY', 'AGENT_KEY', 'KORENET_AGENT_KEY'], serviceName);
  const agentId = firstEnv(env, ['FLEET_AGENT_ID', 'AGENT_BOT_ID', 'KORENET_AGENT_ID'], agentKey);
  const displayName = firstEnv(env, ['FLEET_AGENT_DISPLAY_NAME'], agentKey);
  return { agentKey, agentId, displayName };
}

export function loadConfigFromEnv(serviceName: string, env: NodeJS.ProcessEnv = process.env): AgentSelfHeartbeatConfig {
  const identity = resolveIdentity(serviceName, env);
  const suffix = agentEnvSuffix(identity.agentKey);
  let keyValue = firstEnv(env, [`LICK_KEY_${suffix}`, `AGENT_LICK_HMAC_KEY_${suffix}`, 'AGENT_LICK_HMAC_KEY']);
  let keyScope = 'agent';
  if (!keyValue) {
    keyValue = firstEnv(env, ['LICK__HmacKey', 'LICK_HMAC_KEY', 'KORE_LICK_HMAC_KEY', 'UNIVERSAL_LICK_HMAC_KEY']);
    keyScope = 'shared-fallback';
  }
  return {
    enabled: truthy(env['AGENT_SELF_HEARTBEAT_ENABLED'], true),
    identity,
    apiBaseUrl: firstEnv(env, ['FLEET_API_BASE_URL', 'Fleet__ApiBaseUrl', 'KORENET_API_URL'], 'http://fastapi:8080'),
    serviceBusTopic: firstEnv(env, ['Fleet__HeartbeatTopic'], 'sentinel-events'),
    intervalSeconds: Number(firstEnv(env, ['AGENT_SELF_HEARTBEAT_INTERVAL_SECONDS'], '120')),
    lickKey: decodeLickKey(keyValue),
    lickKeyScope: keyValue ? keyScope : 'missing',
    errorCount: Number(firstEnv(env, ['AGENT_SELF_HEARTBEAT_ERROR_COUNT'], '0')),
    currentLoad: Number(firstEnv(env, ['AGENT_SELF_HEARTBEAT_CURRENT_LOAD'], '0.05')),
  };
}

export class AgentSelfHeartbeatEmitter {
  private timer?: NodeJS.Timeout;
  private busSender?: ServiceBusSender;
  private stopped = false;

  constructor(
    private readonly config: AgentSelfHeartbeatConfig,
    private readonly sbClient: ServiceBusClient,
    private readonly log: LogFn,
  ) {}

  start(): boolean {
    if (!this.config.enabled) {
      this.log('agent self-heartbeat disabled', this.baseFields({ enabled: false }));
      return false;
    }
    if (this.timer) return true;
    this.stopped = false;
    const initialDelayMs = Math.min(5, this.config.intervalSeconds) * 1000;
    this.timer = setTimeout(() => void this.tick(), initialDelayMs);
    this.timer.unref?.();
    return true;
  }

  stop(): void {
    this.stopped = true;
    if (this.timer) clearTimeout(this.timer);
    this.timer = undefined;
  }

  private async tick(): Promise<void> {
    if (this.stopped) return;
    await this.emitOnce();
    if (this.stopped) return;
    this.timer = setTimeout(() => void this.tick(), this.config.intervalSeconds * 1000);
    this.timer.unref?.();
  }

  async emitOnce(): Promise<HeartbeatDeliveryResult> {
    const envelope = this.envelope();
    const result: HeartbeatDeliveryResult = {
      agentId: envelope.agentId,
      publisherAgentId: envelope.publisherAgentId,
      correlationId: envelope.correlationId,
      http: { attempted: Boolean(this.config.apiBaseUrl), ok: false },
      bus: { attempted: true, ok: false },
    };
    if (this.config.apiBaseUrl) result.http = await this.postHttp(envelope);
    result.bus = await this.publishBus(envelope);
    this.log('agent self-heartbeat emitted', this.baseFields({
      correlationId: envelope.correlationId,
      http: result.http,
      bus: result.bus,
    }));
    return result;
  }

  private envelope(): Record<string, string | number> & {
    agentId: string;
    agentKey: string;
    displayName: string;
    source: string;
    publisherAgentId: string;
    reportedAt: string;
    correlationId: string;
  } {
    return {
      agentId: this.config.identity.agentId,
      agentKey: this.config.identity.agentKey,
      displayName: this.config.identity.displayName,
      source: 'self',
      publisherAgentId: this.config.identity.agentId,
      errorCount: this.config.errorCount,
      currentLoad: this.config.currentLoad,
      reportedAt: new Date().toISOString(),
      correlationId: randomUUID().replace(/-/g, ''),
    };
  }

  private lickHeaders(body: Record<string, never>): Record<string, string> {
    if (!this.config.lickKey) return {};
    const canonical = JSON.stringify(body);
    const timestamp = Math.floor(Date.now() / 1000).toString();
    const signature = createHmac('sha256', this.config.lickKey)
      .update(`${canonical}\n${timestamp}`, 'utf8')
      .digest('hex')
      .toLowerCase();
    return {
      'x-lick-ts': timestamp,
      'x-lick-sig': signature,
      'x-lick-signer': this.config.identity.agentKey,
      'X-Kore-LICK-Signature': signature,
      'X-Kore-LICK-Timestamp': timestamp,
      'X-Kore-LICK-Nonce': randomUUID().replace(/-/g, ''),
    };
  }

  private async postHttp(envelope: Record<string, string | number>): Promise<HeartbeatDeliveryResult['http']> {
    const agent = encodeURIComponent(this.config.identity.agentId);
    const url = `${this.config.apiBaseUrl.replace(/\/+$/, '')}/api/v1/fleet/agents/${agent}/heartbeat`;
    const body: Record<string, never> = {};
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10_000);
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
          'X-Correlation-Id': String(envelope['correlationId']),
          'X-Heartbeat-Source': 'self',
          'X-Agent-Error-Count': String(this.config.errorCount),
          'X-Agent-Key': this.config.identity.agentKey,
          'X-Publisher-Agent-Id': this.config.identity.agentId,
          ...this.lickHeaders(body),
        },
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      return { attempted: true, ok: response.ok, status: response.status };
    } catch (error) {
      return { attempted: true, ok: false, status: 0, error: error instanceof Error ? error.message : String(error) };
    } finally {
      clearTimeout(timeout);
    }
  }

  private async publishBus(envelope: Record<string, string | number>): Promise<HeartbeatDeliveryResult['bus']> {
    try {
      this.busSender ??= this.sbClient.createSender(this.config.serviceBusTopic);
      await this.busSender.sendMessages({
        body: JSON.stringify(envelope),
        contentType: 'application/json',
        subject: 'agent.heartbeat',
        messageId: String(envelope['correlationId']),
        applicationProperties: {
          agentId: envelope['agentId'],
          publisherAgentId: envelope['publisherAgentId'],
          heartbeat: 'true',
        },
      });
      return { attempted: true, ok: true };
    } catch (error) {
      return { attempted: true, ok: false, error: error instanceof Error ? error.message : String(error) };
    }
  }

  private baseFields(extra: Record<string, unknown>): Record<string, unknown> {
    return {
      eventType: 'fleet.agent.self_heartbeat',
      agentKey: this.config.identity.agentKey,
      agentId: this.config.identity.agentId,
      lickKeyScope: this.config.lickKeyScope,
      ...extra,
    };
  }
}

export function startAgentSelfHeartbeat(
  serviceName: string,
  sbClient: ServiceBusClient,
  log: LogFn,
  env: NodeJS.ProcessEnv = process.env,
): AgentSelfHeartbeatEmitter {
  const emitter = new AgentSelfHeartbeatEmitter(loadConfigFromEnv(serviceName, env), sbClient, log);
  emitter.start();
  return emitter;
}
