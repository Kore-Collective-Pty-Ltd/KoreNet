import { readFile } from 'node:fs/promises';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { z } from 'zod';

const origin = 'https://mcp-sovereign.korenet.cloud';
const resource = origin + '/.well-known/oauth-protected-resource';
const scope = 'api://b145aae8-d696-45db-b2f3-edb06cf75c32/KoreNet.';
const names = z.array(z.string());
const scopes = names.refine(values => ['Read', 'Write'].every(s => values.includes(scope + s)));
const metadata = z.object({
  resource: z.literal(origin), authorization_servers: z.tuple([z.literal(origin)]),
  bearer_methods_supported: z.tuple([z.literal('header')]), scopes_supported: scopes,
});
const issuer = z.object({
  issuer: z.literal(origin), authorization_endpoint: z.literal(origin + '/oauth/authorize'),
  token_endpoint: z.literal(origin + '/oauth/token'), scopes_supported: scopes,
  code_challenge_methods_supported: z.tuple([z.literal('S256')]),
  token_endpoint_auth_methods_supported: z.tuple([z.literal('none')]),
  response_types_supported: z.tuple([z.literal('code')]),
  grant_types_supported: names.refine(values => ['authorization_code', 'refresh_token'].every(s => values.includes(s))),
});

export async function gatewayOAuth(request = fetch) {
  const options = { redirect: 'error' as const, signal: AbortSignal.timeout(8000) };
  const read = async (url: string) => {
    const response = await request(url, options);
    if (response.status !== 200) throw new Error('Metadata unavailable');
    return response.json();
  };
  const [root, path, auth, challenge] = await Promise.all([
    read(resource), read(resource + '/mcp'), read(origin + '/.well-known/oauth-authorization-server'),
    request(origin + '/mcp', { ...options, method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list', params: {} }) }),
  ]);
  await challenge.body?.cancel();
  const header = challenge.headers.get('www-authenticate') ?? '';
  const match = header.match(/(?:^Bearer\s+|,\s*)resource_metadata="([^"]+)"(?:,|$)/i);
  const checks = { protectedResource: metadata.safeParse(root).success, mcpResource: metadata.safeParse(path).success,
    authorizationServer: issuer.safeParse(auth).success,
    bearerChallenge: challenge.status === 401 && /^Bearer\s/i.test(header) && match?.[1] === resource };
  return { status: Object.values(checks).every(Boolean) ? 'VALIDATED' : 'MISMATCH', checks,
    interactiveLoginVerified: false, tokenRenewalVerified: false };
}

const pinned = ['korenet_discover', 'korenet_mcp_tools', 'korenet_mcp_call',
  'nodedesk_sovereign_call', 'executor_requirements', 'executor_readiness'];
const controls = ['hub_active_tools', 'hub_search_tools', 'hub_swap_tools', 'hub_discover_server'];
const result = z.object({ isError: z.literal(false).optional(),
  content: z.tuple([z.object({ type: z.literal('text'), text: z.string() })]) });

export async function inspectHub(client: Pick<Client, 'listTools' | 'callTool'>, correlationId: string) {
  const signal = AbortSignal.timeout(20000);
  const tools = new Set<string>(), cursors = new Set<string>();
  let cursor: string | undefined;
  do {
    const page = await client.listTools({ cursor }, { signal });
    for (const tool of page.tools) tools.add(tool.name);
    cursor = page.nextCursor;
    if (cursor === undefined) break;
    if (!cursor || cursors.has(cursor) || cursors.size >= 9) throw new Error('Invalid catalogue pagination');
    cursors.add(cursor);
  } while (cursor);
  if (![...controls, ...pinned].every(n => tools.has(n))) return { status: 'INCOMPLETE_PALETTE' };
  const call = async (name: string, args = {}) => {
    const raw = await client.callTool({ name, arguments: args }, undefined, { signal });
    return JSON.parse(result.parse(raw).content[0].text) as unknown;
  };
  const snapshot = z.object({ authorizationChanged: z.literal(false), revision: z.number().int().nonnegative(),
    pinned: names, active: names, discoveryTools: names }).parse(await call('hub_active_tools'));
  if (!pinned.every(n => snapshot.pinned.includes(n) && snapshot.active.includes(n)) ||
      !controls.every(n => snapshot.discoveryTools.includes(n))) return { status: 'INCONSISTENT_PALETTE' };
  const search = z.object({ revision: z.literal(snapshot.revision), tools: z.array(z.object({ name: z.string() })) })
    .parse(await call('hub_search_tools', { query: 'agents_inbox' }));
  const inboxListed = search.tools.some(t => t.name === 'agents_inbox');
  const discovery = z.object({ provenance: z.object({
    correlationId: z.literal(correlationId), authenticationMethod: z.literal('entra-oauth'),
    fabricated: z.literal(false), policyDecision: z.literal('ALLOW_READ'),
    timestampUtc: z.string().datetime().refine(t => Math.abs(Date.now() - Date.parse(t)) < 120000),
  }), result: z.object({ error: z.undefined(), success: z.literal(true).optional(),
    mcpServers: z.array(z.object({ server: z.string().min(1) })).nonempty() }) })
    .parse(await call('korenet_discover', { correlationId }));
  const bobListed = discovery.result.mcpServers.some(s => s.server === 'bob');
  return { status: inboxListed && bobListed ? 'VALIDATED' : 'PARTIAL', sessionVerified: true,
    inboxListed, bobListed, bobInvocationVerified: false, acknowledgementVerified: false };
}

export async function gatewayHub(correlationId: string, tokenFile = process.env.BOB_GATEWAY_HUB_TOKEN_FILE) {
  if (!tokenFile) return { status: 'NOT_CONFIGURED', sessionVerified: false };
  const token = z.string().regex(/^[^\s]+$/).parse((await readFile(tokenFile, 'utf8')).trim());
  const endpoint = new URL(origin + '/mcp');
  const client = new Client({ name: 'bob-gateway-validation', version: '1.0.0' });
  const transport = new StreamableHTTPClientTransport(endpoint, {
    fetch: (url, init) => {
      if (String(url) !== endpoint.href) throw new Error('Unexpected MCP endpoint');
      const headers = new Headers(init?.headers);
      headers.set('Authorization', 'Bearer ' + token);
      const signal = AbortSignal.timeout(10000);
      return fetch(endpoint, { ...init, headers, redirect: 'error',
        signal: init?.signal ? AbortSignal.any([init.signal, signal]) : signal });
    },
  });
  try {
    await client.connect(transport, { timeout: 10000 });
    if (!transport.sessionId) return { status: 'NO_SESSION', sessionVerified: false };
    return await inspectHub(client, correlationId);
  } finally {
    try { if (transport.sessionId) await transport.terminateSession(); }
    finally { await client.close(); }
  }
}
