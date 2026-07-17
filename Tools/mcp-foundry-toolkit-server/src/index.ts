/**
 * KoreNet MCP Foundry Toolkit Server
 *
 * Azure AI Foundry / Azure OpenAI control surface for the fleet:
 *   - foundry.listModels — list deployments (Azure OpenAI) or models (Foundry project)
 *   - foundry.invoke     — chat-completion invocation of a deployment
 *   - foundry.evalStatus — read continuous-eval / status for a fleet agent
 *
 * Supports two endpoint modes ("openai" | "project") with strict endpoint and
 * api-version validation. Fails closed: missing endpoint/key/api-version or a
 * non-2xx response raises a real error. Foundry credentials are runtime secrets
 * (Key Vault via CSI), never embedded in code.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type EndpointMode = 'openai' | 'project';

const SERVICE_NAME = 'mcp-foundry-toolkit-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const RAW_FOUNDRY_ENDPOINT = (process.env['AZURE_AI_FOUNDRY_ENDPOINT'] ?? process.env['AZURE_OPENAI_ENDPOINT'] ?? '').replace(/\/+$/, '');
const FOUNDRY_API_KEY = process.env['AZURE_AI_FOUNDRY_API_KEY'] ?? process.env['AZURE_OPENAI_API_KEY'] ?? '';
const FOUNDRY_API_VERSION = process.env['AZURE_OPENAI_API_VERSION'] ?? '';
const PROJECT_API_VERSION = process.env['AZURE_AI_PROJECT_API_VERSION'] ?? '';
const ENDPOINT_MODE_RAW = (process.env['FOUNDRY_ENDPOINT_MODE'] ?? process.env['AZURE_FOUNDRY_ENDPOINT_MODE'] ?? 'openai').trim().toLowerCase();
const ENDPOINT_MODE: EndpointMode | null = ENDPOINT_MODE_RAW === 'openai' || ENDPOINT_MODE_RAW === 'project' ? ENDPOINT_MODE_RAW : null;
const DEFAULT_DEPLOYMENT = process.env['OPENAI_DEFAULT_DEPLOYMENT'] ?? process.env['AZURE_OPENAI_DEPLOYMENT'] ?? '';
const KORENET_API_BASE_URL = (process.env['KORENET_API_URL'] ?? process.env['KORENET_API_BASE_URL'] ?? '').replace(/\/+$/, '');
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? (KORENET_API_BASE_URL ? `${KORENET_API_BASE_URL}/.default` : '');
const FOUNDRY_TIMEOUT_MS = parseInt(process.env['FOUNDRY_TIMEOUT_MS'] ?? '30000', 10);

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context },
      contentType: 'application/json',
      correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
  } finally {
    await sender.close();
  }
}

// ---------------------------------------------------------------------------
// Foundry endpoint validation + request helpers
// ---------------------------------------------------------------------------

function foundryConfigured(): boolean {
  if (!RAW_FOUNDRY_ENDPOINT || !FOUNDRY_API_KEY || !ENDPOINT_MODE) return false;
  return ENDPOINT_MODE === 'project' ? Boolean(PROJECT_API_VERSION) : Boolean(FOUNDRY_API_VERSION);
}

function requireFoundry(): { endpoint: string; mode: EndpointMode; apiVersion: string } {
  if (!RAW_FOUNDRY_ENDPOINT) throw new Error('AZURE_AI_FOUNDRY_ENDPOINT (or AZURE_OPENAI_ENDPOINT) is not configured');
  if (!FOUNDRY_API_KEY) throw new Error('AZURE_AI_FOUNDRY_API_KEY (or AZURE_OPENAI_API_KEY) is not configured');
  if (!ENDPOINT_MODE) throw new Error('FOUNDRY_ENDPOINT_MODE must be set to either "openai" or "project"');
  if (/^REPLACE_WITH_|^<.+>$/i.test(RAW_FOUNDRY_ENDPOINT)) {
    throw new Error('AZURE_AI_FOUNDRY_ENDPOINT/AZURE_OPENAI_ENDPOINT contains placeholder text and must be set to a real URL');
  }
  let parsed: URL;
  try {
    parsed = new URL(RAW_FOUNDRY_ENDPOINT);
  } catch {
    throw new Error('AZURE_AI_FOUNDRY_ENDPOINT/AZURE_OPENAI_ENDPOINT must be a valid absolute URL');
  }
  if (!/^https?:$/.test(parsed.protocol)) {
    throw new Error('AZURE_AI_FOUNDRY_ENDPOINT/AZURE_OPENAI_ENDPOINT must use http or https');
  }
  const isProjectEndpoint = /\/api\/projects\//i.test(parsed.pathname);
  if (ENDPOINT_MODE === 'openai') {
    if (!FOUNDRY_API_VERSION) throw new Error('AZURE_OPENAI_API_VERSION is not configured');
    if (isProjectEndpoint) {
      throw new Error('Project-scoped endpoint detected while FOUNDRY_ENDPOINT_MODE=openai. Use an Azure OpenAI resource endpoint (for example: https://<resource>.openai.azure.com), or switch to FOUNDRY_ENDPOINT_MODE=project.');
    }
    return { endpoint: RAW_FOUNDRY_ENDPOINT, mode: 'openai', apiVersion: FOUNDRY_API_VERSION };
  }
  if (!PROJECT_API_VERSION) throw new Error('AZURE_AI_PROJECT_API_VERSION is not configured');
  if (!isProjectEndpoint) {
    throw new Error('Project mode requires a project-scoped endpoint (for example: https://<host>/api/projects/<project-name>).');
  }
  return { endpoint: RAW_FOUNDRY_ENDPOINT, mode: 'project', apiVersion: PROJECT_API_VERSION };
}

async function foundryRequest(fullUrl: string, body: Record<string, unknown> | null, correlationId: string): Promise<{ choices?: Array<{ message?: { content?: string } }>; usage?: unknown; [k: string]: unknown }> {
  const headers: Record<string, string> = { Accept: 'application/json', 'api-key': FOUNDRY_API_KEY, 'x-correlation-id': correlationId };
  if (body) headers['Content-Type'] = 'application/json';
  const response = await fetch(fullUrl, {
    method: body ? 'POST' : 'GET',
    headers,
    ...(body ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(FOUNDRY_TIMEOUT_MS),
  });
  const text = await response.text();
  if (!response.ok) throw new Error(`Foundry API error ${response.status}: ${text.slice(0, 300)}`);
  try {
    return JSON.parse(text);
  } catch {
    throw new Error(`Foundry API returned non-JSON: ${text.slice(0, 200)}`);
  }
}

async function korenetGet(path: string, correlationId: string): Promise<unknown> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL (or KORENET_API_URL) is required for foundry.evalStatus');
  const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId };
  if (KORENET_API_SCOPE) {
    const token = await credential.getToken(KORENET_API_SCOPE);
    if (!token?.token) throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
    headers['Authorization'] = `Bearer ${token.token}`;
  }
  const response = await fetch(`${KORENET_API_BASE_URL}${path}`, { method: 'GET', headers, signal: AbortSignal.timeout(FOUNDRY_TIMEOUT_MS) });
  if (!response.ok) throw new Error(`KoreNet API error ${response.status} for ${path}: ${(await response.text()).slice(0, 300)}`);
  // Tolerant parse: upstream may return plain-text (e.g. "Healthy"); avoid a JSON parse throw.
  const text = await response.text();
  if (text.length === 0) return {} as unknown;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return { status: text.trim(), raw: text } as unknown;
  }
}

async function tool<T>(name: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try {
    const data = await op();
    log(correlationId, 'LOW', name, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${name.replace(/\./g, '_').toUpperCase()}_FAILED`, `${name} failed: ${message}`, context);
    return createToolFailureResult(name, correlationId, { context }, err);
  }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // Dual-register: expose every tool under a dot-free (compliant) name AND its
  // legacy dotted name so existing callers keep working during migration.
  {
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
    (mcpServer as any).tool = (toolName: string, ...rest: unknown[]) => {
      const compliant = toolName.replace(/\./g, '_');
      const registration = _rawTool(compliant, ...rest);
      if (compliant !== toolName) {
        try { _rawTool(toolName, ...rest); } catch { /* alias best-effort */ }
      }
      return registration;
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'foundry.listModels',
    'List Azure AI Foundry / Azure OpenAI deployments.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('foundry.listModels', corrId, async () => {
        const { endpoint, mode, apiVersion } = requireFoundry();
        const path = mode === 'project'
          ? `/models?api-version=${encodeURIComponent(apiVersion)}`
          : `/openai/deployments?api-version=${encodeURIComponent(apiVersion)}`;
        const deployments = await foundryRequest(`${endpoint}${path}`, null, corrId);
        return { correlationId: corrId, timestamp: new Date().toISOString(), tool: 'foundry.listModels', deployments, api: mode === 'project' ? 'project-models' : 'openai-deployments', mode };
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'foundry.invoke',
    'Invoke a Foundry / OpenAI model deployment (chat completion).',
    {
      prompt: z.string().min(1),
      deployment: z.string().optional(),
      maxTokens: z.number().int().min(1).max(32000).optional(),
      temperature: z.number().min(0).max(2).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ prompt, deployment, maxTokens, temperature, correlationId }: { prompt: string; deployment?: string; maxTokens?: number; temperature?: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('foundry.invoke', corrId, async () => {
        const { endpoint, mode, apiVersion } = requireFoundry();
        const targetDeployment = deployment ?? DEFAULT_DEPLOYMENT;
        if (!targetDeployment) throw new Error('deployment is required (or OPENAI_DEFAULT_DEPLOYMENT/AZURE_OPENAI_DEPLOYMENT must be set)');
        const isProjectMode = mode === 'project';
        const chatBody: Record<string, unknown> = {
          messages: [{ role: 'user', content: prompt }],
          max_tokens: maxTokens ?? 800,
          temperature: temperature !== undefined ? temperature : 0.2,
          user: corrId,
        };
        if (isProjectMode) chatBody['model'] = targetDeployment;
        const path = isProjectMode
          ? `/models/chat/completions?api-version=${encodeURIComponent(apiVersion)}`
          : `/openai/deployments/${encodeURIComponent(targetDeployment)}/chat/completions?api-version=${encodeURIComponent(apiVersion)}`;
        const data = await foundryRequest(`${endpoint}${path}`, chatBody, corrId);
        const output = data.choices?.[0]?.message?.content ?? null;
        return { correlationId: corrId, timestamp: new Date().toISOString(), tool: 'foundry.invoke', deployment: targetDeployment, output, usage: data.usage ?? null, api: isProjectMode ? 'project-chat-completions' : 'chat-completions', mode };
      }, { deployment });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'foundry.evalStatus',
    'Read continuous-eval / status for a KoreNet fleet agent. READ-ONLY.',
    { agentSlug: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ agentSlug, correlationId }: { agentSlug: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('foundry.evalStatus', corrId, async () => {
        const status = await korenetGet(`/api/v1/fleet/agents/${encodeURIComponent(agentSlug)}/status`, corrId);
        return { correlationId: corrId, timestamp: new Date().toISOString(), tool: 'foundry.evalStatus', agentSlug, status };
      }, { agentSlug });
    }
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health (shared fleet pattern)
// ---------------------------------------------------------------------------

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) return body.some(isInitializeRequestBody);
  if (body === null || typeof body !== 'object') return false;
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(sessions: Map<string, StatefulMcpSession>, req: Request, res: Response): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) {
      res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId) => {
        sessions.set(newSessionId, { server, transport });
      },
      onsessionclosed: (closedSessionId) => {
        sessions.delete(closedSessionId);
      },
    });
    transport.onclose = () => {
      if (transport.sessionId) sessions.delete(transport.sessionId);
    };
    session = { server, transport };
    try {
      await server.connect(transport);
    } catch {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null });
      return;
    }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
    return;
  }

  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) =>
  res.status(200).json({ status: 'healthy', service: SERVICE_NAME, endpointMode: ENDPOINT_MODE ?? 'invalid', foundryConfigured: foundryConfigured(), defaultDeployment: DEFAULT_DEPLOYMENT || null, timestamp: new Date().toISOString() })
);
app.get('/readyz', (_req, res) => {
  if (!foundryConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Foundry endpoint/key/api-version not fully configured' });
  return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => {
      try {
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err: unknown) {
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
