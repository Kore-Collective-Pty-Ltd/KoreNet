export function fleetMcpUrls(server: string, env: NodeJS.ProcessEnv = process.env): string[] {
  if (!/^[a-z0-9][a-z0-9-]{0,59}$/.test(server)) throw new Error('Invalid fleet MCP server name');
  const envKey = `FLEET_MCP_${server.toUpperCase().replace(/-/g, '_')}_URL`;
  // Registry key "runbook" is backed by the actual mcp-runbook-executor Service.
  // Keep the registry key, identity headers and downstream execution gates intact.
  const service = server === 'runbook' ? 'runbook-executor' : server;
  const urls = [env[envKey],
    `http://mcp-${service}.korenet-copilot.svc.cluster.local:8080/mcp`,
    // Payments has a declared Service in korenet-copilot only; avoid masking
    // its real failure with a lookup in the unrelated default namespace.
    server === 'payments' ? undefined : `http://mcp-${service}.default.svc.cluster.local:8080/mcp`];
  return [...new Set(urls.filter((u): u is string => Boolean(u)).map(u => u.replace(/\/+$/, '')))];
}
