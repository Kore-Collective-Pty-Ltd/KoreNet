// Registry keys and short names backed by a differently named Service.
// Keep the registry key, identity headers and downstream execution gates intact.
const SERVICE_ALIASES: Record<string, string> = {
  runbook: 'runbook-executor',
  fabric: 'fabric-proxy',
  treasury: 'treasury-ops',
};

export const BENJII_MCP_CANONICAL_URL = 'http://benjii-prime.default.svc.cluster.local/mcp';

export function configuredBenjiiMcp(env: NodeJS.ProcessEnv = process.env): string | undefined {
  const binding = env.FLEET_MCP_BENJII_PRIME_URL?.trim().replace(/\/+$/, '');
  return binding === BENJII_MCP_CANONICAL_URL ? binding : undefined;
}

// Declaration only: transport health and authorization are verified by tools/list.
export function withBenjiiDiscovery(value: unknown, env: NodeJS.ProcessEnv = process.env): unknown {
  if (!configuredBenjiiMcp(env) || !value || typeof value !== 'object') return value;
  const data = value as Record<string, unknown>;
  const rows = data.mcpServers;
  if (!Array.isArray(rows) || data.error || data.success === false ||
      rows.some(row => typeof row?.server !== 'string') ||
      rows.some(row => row.server.toLowerCase() === 'benjii-prime')) return value;
  return { ...data, mcpServers: [...rows, {
    server: 'benjii-prime', transport: 'direct-session', declaredOnly: true,
    description: 'Private read-only Benjii MCP binding. Verify authenticated tools/list; not API invoke or mission completion.'
  }] };
}

export function fleetMcpUrls(server: string, env: NodeJS.ProcessEnv = process.env): string[] {
  if (!/^[a-z0-9][a-z0-9-]{0,59}$/.test(server)) throw new Error('Invalid fleet MCP server name');
  // Bob is the dedicated mTLS executor only — it has no generic fleet endpoint.
  // Surface the correct path rather than an opaque upstream 401.
  if (server === 'bob') throw new Error('bob is the dedicated mTLS executor — use executor.readiness / executor.requirements, not a generic fleet call');
  const envKey = `FLEET_MCP_${server.toUpperCase().replace(/-/g, '_')}_URL`;
  // Benjii's signed requests may target only its canonical private Service.
  if (server === 'benjii-prime') {
    const binding = configuredBenjiiMcp(env);
    if (!binding) throw new Error('BENJII_MCP_BINDING_REQUIRED: configure the verified canonical private MCP transport');
    return [binding];
  }
  // K-ALEF and MQSGA share Service kalef but expose distinct MCP paths
  // (services/kalef/k8s.yaml, config/fleet/mcp-hub.json). Keep overrides
  // exclusive to their registry key and preserve downstream JWT/LICK checks.
  if (server === 'kalef' || server === 'mqsga') {
    const path = server === 'mqsga' ? '/mqsga/mcp' : '/mcp';
    const canonical = `http://kalef.default.svc.cluster.local:8080${path}`;
    return [(env[envKey] || canonical).replace(/\/+$/, '')];
  }
  const service = Object.hasOwn(SERVICE_ALIASES, server) ? SERVICE_ALIASES[server] : server;
  const urls = [env[envKey],
    `http://mcp-${service}.korenet-copilot.svc.cluster.local:8080/mcp`,
    // Payments has a declared Service in korenet-copilot only; avoid masking
    // its real failure with a lookup in the unrelated default namespace.
    server === 'payments' ? undefined : `http://mcp-${service}.default.svc.cluster.local:8080/mcp`];
  return [...new Set(urls.filter((u): u is string => Boolean(u)).map(u => u.replace(/\/+$/, '')))];
}

// Direct sessions bypass the API invoke registry. This is metadata only.
// The legacy PostgreSQL server was retired (#7978). Older API replicas
// may still advertise it, so preserve that observation separately instead
// of suggesting a dead or non-authoritative payment data source.
export function withDriveDiscovery(value: unknown, server?: string): unknown {
  if (!value || typeof value !== 'object') return value;
  const data = value as Record<string, unknown>;
  const rows = data.mcpServers;
  if (!Array.isArray(rows) || data.error || data.success === false ||
      rows.some(row => typeof row?.server !== 'string')) return value;
  const retired = rows.filter(row => row.server.toLowerCase() === 'postgres');
  const active = rows.filter(row => row.server.toLowerCase() !== 'postgres');
  if (!active.some(row => row.server.toLowerCase() === 'sql')) {
    active.push({
      server: 'sql', transport: 'direct-session', declaredOnly: true,
      description: 'Azure SQL KoreNetProd read-only MCP. Verify with korenet.mcp_tools before use. API invoke is not implied.'
    });
  }
  if (server && !active.some(row => row.server.toLowerCase() === server.toLowerCase())) {
    active.push({
      server, transport: 'direct-session', declaredOnly: true,
      description: 'Work IQ OneDrive via direct gateway session. Verify with korenet.mcp_tools before use. API invoke is not implied.'
    });
  }
  if (!retired.length && active.length === rows.length) return value;
  return { ...data, mcpServers: active,
    ...(retired.length ? { retiredCatalogueEntries: retired.map(row => row.server) } : {}) };
}
