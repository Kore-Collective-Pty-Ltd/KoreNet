// Credentials for fleet MCP peers that do not accept the connector identity
// headers. Each credential is released only to the peer's declared hosts, so an
// environment URL override cannot exfiltrate it.
import { createHash, createHmac, randomBytes } from 'node:crypto';

const KALEF_SERVERS = new Set(['kalef', 'mqsga']);
const KALEF_HOSTS = new Set(['kalef.default.svc.cluster.local', 'mcp-kalef.korenet.cloud']);
const SELF_SERVER = 'sovereign-gateway';
const SELF_HOSTS = new Set([
  'mcp-sovereign-gateway.korenet-copilot.svc.cluster.local', 'mcp-sovereign.korenet.cloud', 'localhost', '127.0.0.1',
]);

export type PeerHeaders = (body: Buffer) => Record<string, string>;

export function requiresReadOnlyCall(server: string): boolean {
  return KALEF_SERVERS.has(server);
}

function trustedUrl(url: string, hosts: Set<string>, server: string): URL {
  const parsed = new URL(url);
  const clear = parsed.protocol === 'http:' &&
    (parsed.hostname.endsWith('.svc.cluster.local') || parsed.hostname === 'localhost' || parsed.hostname === '127.0.0.1');
  if (!hosts.has(parsed.hostname) || !(clear || parsed.protocol === 'https:')) {
    throw new Error(`${server} credential is not released to host ${parsed.hostname}`);
  }
  return parsed;
}

/** Bearer + per-request LICK signature matching services/kalef/app.py. */
export function kalefHeaders(url: string, env: NodeJS.ProcessEnv = process.env): PeerHeaders {
  const path = trustedUrl(url, KALEF_HOSTS, 'kalef').pathname;
  const token = env['KALEF_MCP_TOKEN'];
  const keyId = env['KALEF_MCP_LICK_KEY_ID'];
  const key = env['KALEF_MCP_LICK_KEY'];
  if (!token || !keyId || !key) {
    throw new Error('kalef MCP credential not provisioned (KALEF_MCP_TOKEN, KALEF_MCP_LICK_KEY_ID, KALEF_MCP_LICK_KEY)');
  }
  return body => {
    const timestamp = String(Math.floor(Date.now() / 1000));
    const nonce = randomBytes(16).toString('hex');
    const digest = createHash('sha256').update(body).digest('hex');
    return {
      Authorization: `Bearer ${token}`,
      'X-Kore-LICK-KeyId': keyId,
      'X-Kore-LICK-Timestamp': timestamp,
      'X-Kore-LICK-Nonce': nonce,
      'X-Kore-LICK-Signature': createHmac('sha256', key).update(`${timestamp}.${nonce}.POST.${path}.${digest}`).digest('hex'),
    };
  };
}

/** Resolves peer credentials, or undefined when the server uses the default identity. */
export function peerHeaders(server: string, method: string, url: string, env: NodeJS.ProcessEnv = process.env): PeerHeaders | undefined {
  if (KALEF_SERVERS.has(server)) return kalefHeaders(url, env);
  if (server !== SELF_SERVER) return undefined;
  // Self-discovery only: executing through itself would swap the caller's identity for the shared bearer.
  if (method !== 'tools/list' && method !== 'initialize') {
    throw new Error('sovereign-gateway tools must be called directly, not proxied through itself');
  }
  trustedUrl(url, SELF_HOSTS, SELF_SERVER);
  const token = env['SOVEREIGN_MCP_AUTH_TOKEN'];
  if (!token) throw new Error('sovereign-gateway self-discovery credential not provisioned (SOVEREIGN_MCP_AUTH_TOKEN)');
  return () => ({ Authorization: `Bearer ${token}` });
}

// The kalef gateway credential covers reads only; feedback writes keep their own channel.
// Held here, not taken from the peer's readOnlyHint, and mirrors tier=Read in services/kalef/mcp_tools.py.
export const KALEF_READ_TOOLS: ReadonlySet<string> = new Set([
  'omega50_get_programme_status', 'omega50_get_campaign_progress', 'omega50_get_blockers',
  'omega50_get_pending_approvals', 'omega50_get_recent_deployments', 'omega50_get_certification_status',
  'omega50_get_handover_status', 'kpaef_get_worker_health', 'kpaef_get_campaign_status', 'kpaef_get_task_evidence',
  'korenet_get_incidents', 'korenet_get_pipeline_health', 'korenet_get_node_health', 'mqsga_get_audit_status',
  'mqsga_get_certification_evidence', 'agent_get_evaluation_status', 'agent_get_learning_status',
  'agent_get_recent_improvements',
]);

export function assertReadOnlyTool(toolName: unknown): void {
  if (typeof toolName !== 'string' || !KALEF_READ_TOOLS.has(toolName)) {
    throw new Error(`Tool ${String(toolName)} is not an allow-listed read-only kalef tool`);
  }
}
