/**
 * Minimal MCP JSON-RPC over Streamable-HTTP client.
 *
 * Used ONLY to honour the fleet write/read contracts:
 *   - reads  → the SQL MCP server (sql-mcp / mcp-sql, Azure SQL) via `sql_query`
 *   - writes → the fabric-proxy MCP server (fabric-proxy-mcp) via `fabric_*`
 *
 * We never talk to the database directly and never issue a Fabric write except
 * through the fabric-proxy front door — this client is that hop. It performs a
 * single-shot `initialize` handshake, captures the `mcp-session-id`, then calls
 * `tools/call`. Responses may be JSON or SSE (`text/event-stream`); both are
 * parsed. Any non-2xx / JSON-RPC error is thrown so the caller can fail-closed.
 */

import { v4 as uuidv4 } from 'uuid';

export interface McpCallOptions {
  baseUrl: string;
  toolName: string;
  args: Record<string, unknown>;
  correlationId: string;
  timeoutMs: number;
  headers?: Record<string, string>;
}

interface JsonRpcResponse {
  jsonrpc?: string;
  id?: unknown;
  result?: { content?: Array<{ type?: string; text?: string }>; isError?: boolean };
  error?: { code?: number; message?: string; data?: unknown };
}

function parseMaybeSse(contentType: string | null, body: string): JsonRpcResponse {
  const text = body.trim();
  if (contentType && contentType.includes('text/event-stream')) {
    // Take the last `data:` line — the terminal JSON-RPC payload of the stream.
    const dataLines = text
      .split(/\r?\n/)
      .filter((l) => l.startsWith('data:'))
      .map((l) => l.slice('data:'.length).trim())
      .filter((l) => l.length > 0);
    const last = dataLines[dataLines.length - 1];
    if (!last) throw new Error('MCP SSE response contained no data payload');
    return JSON.parse(last) as JsonRpcResponse;
  }
  if (!text) throw new Error('Empty MCP response body');
  return JSON.parse(text) as JsonRpcResponse;
}

async function postJsonRpc(
  baseUrl: string,
  payload: Record<string, unknown>,
  headers: Record<string, string>,
  timeoutMs: number,
): Promise<{ res: Response; parsed: JsonRpcResponse | undefined }> {
  const res = await fetch(baseUrl, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream', ...headers },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(timeoutMs),
  });
  const raw = await res.text();
  let parsed: JsonRpcResponse | undefined;
  if (raw) {
    try {
      parsed = parseMaybeSse(res.headers.get('content-type'), raw);
    } catch {
      parsed = undefined;
    }
  }
  if (!res.ok) {
    throw new Error(`MCP HTTP ${res.status} from ${baseUrl}: ${raw.slice(0, 300)}`);
  }
  return { res, parsed };
}

/**
 * Call a single tool on a remote MCP server. Returns the parsed JSON payload
 * of the first text content block (tools in this fleet return a JSON string).
 */
export async function mcpToolCall(opts: McpCallOptions): Promise<unknown> {
  const baseHeaders: Record<string, string> = {
    'x-correlation-id': opts.correlationId,
    ...(opts.headers ?? {}),
  };

  // 1) initialize — capture the session id the streamable-HTTP transport mints.
  const init = await postJsonRpc(
    opts.baseUrl,
    {
      jsonrpc: '2.0',
      id: uuidv4(),
      method: 'initialize',
      params: {
        protocolVersion: '2024-11-05',
        capabilities: {},
        clientInfo: { name: 'mcp-treasury-ops-server', version: '1.0.0' },
      },
    },
    baseHeaders,
    opts.timeoutMs,
  );
  const sessionId = init.res.headers.get('mcp-session-id') ?? undefined;
  const sessionHeaders: Record<string, string> = sessionId ? { ...baseHeaders, 'mcp-session-id': sessionId } : baseHeaders;

  // 2) notifications/initialized — best effort; some transports require it.
  try {
    await postJsonRpc(opts.baseUrl, { jsonrpc: '2.0', method: 'notifications/initialized' }, sessionHeaders, opts.timeoutMs);
  } catch {
    /* non-fatal */
  }

  // 3) tools/call
  const call = await postJsonRpc(
    opts.baseUrl,
    { jsonrpc: '2.0', id: uuidv4(), method: 'tools/call', params: { name: opts.toolName, arguments: opts.args } },
    sessionHeaders,
    opts.timeoutMs,
  );

  const parsed = call.parsed;
  if (!parsed) throw new Error(`MCP tool ${opts.toolName} returned an unparseable response`);
  if (parsed.error) throw new Error(`MCP tool ${opts.toolName} error ${parsed.error.code ?? ''}: ${parsed.error.message ?? 'unknown'}`);
  if (parsed.result?.isError) {
    const t = parsed.result.content?.[0]?.text ?? 'unknown tool error';
    throw new Error(`MCP tool ${opts.toolName} failed: ${t.slice(0, 300)}`);
  }
  const textBlock = parsed.result?.content?.find((c) => c.type === 'text' && typeof c.text === 'string');
  if (!textBlock?.text) return parsed.result ?? null;
  try {
    return JSON.parse(textBlock.text);
  } catch {
    return { raw: textBlock.text };
  }
}
