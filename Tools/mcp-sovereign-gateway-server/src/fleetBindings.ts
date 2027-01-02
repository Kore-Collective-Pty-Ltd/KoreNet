import { HUB_REGISTRY } from './generated/hubRegistry.js';

// Registry keys and short names backed by a differently named Service.
// Keep the registry key, identity headers and downstream execution gates intact.
const SERVICE_ALIASES: Record<string, string> = {
  runbook: 'runbook-executor',
  fabric: 'fabric-proxy',
  treasury: 'treasury-ops',
};

// Identity headers assert superadmin authority, so they only travel to sovereign hosts. Routing to
// operator-bound external adapters still works; those calls just go without the headers.
export function receivesIdentityHeaders(url: string): boolean {
  let parsed: URL;
  try { parsed = new URL(url); } catch { return false; }
  const host = parsed.hostname;
  if (host === 'localhost' || host === '127.0.0.1' || /\.svc(\.cluster\.local)?$/.test(host)) return true;
  return parsed.protocol === 'https:' && host.endsWith('.korenet.cloud');
}

export function fleetMcpUrls(server: string, env: NodeJS.ProcessEnv = process.env): string[] {
  if (!/^[a-z0-9][a-z0-9-]{0,59}$/.test(server)) throw new Error('Invalid fleet MCP server name');
  // Bob is the dedicated mTLS executor only — it has no generic fleet endpoint.
  // Surface the correct path rather than an opaque upstream 401.
  if (server === 'bob') throw new Error('bob is the dedicated mTLS executor — use executor.readiness / executor.requirements, not a generic fleet call');
  const entry = HUB_REGISTRY.find(e => e.key === server);
  if (entry?.retired) throw new Error(`Fleet MCP server ${server} is retired; use ${entry.replacedBy}`);
  const envKey = `FLEET_MCP_${server.toUpperCase().replace(/-/g, '_')}_URL`;
  // Benjii Prime is a REST control plane, not a declared direct MCP Service.
  // Require an operator-provisioned MCP adapter binding; never guess a DNS name.
  if (server === 'benjii-prime') {
    const binding = env[envKey]?.trim();
    if (!binding) throw new Error('BENJII_MCP_BINDING_REQUIRED: configure FLEET_MCP_BENJII_PRIME_URL for a verified MCP transport');
    return [binding.replace(/\/+$/, '')];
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
  // A declared clusterUrl replaces the port/namespace convention, which would
  // otherwise dial a port the Service does not expose.
  const urls = [env[envKey], ...(entry?.clusterUrl ? [entry.clusterUrl] : [
    `http://mcp-${service}.korenet-copilot.svc.cluster.local:8080/mcp`,
    // Payments has a declared Service in korenet-copilot only; avoid masking
    // its real failure with a lookup in the unrelated default namespace.
    server === 'payments' ? undefined : `http://mcp-${service}.default.svc.cluster.local:8080/mcp`])];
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
