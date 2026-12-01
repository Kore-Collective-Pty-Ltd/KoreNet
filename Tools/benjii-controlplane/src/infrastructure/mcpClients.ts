/**
 * MCP clients — the ONLY sanctioned data paths.
 *
 *  - SqlMcpReadClient: read-only SELECT via sql-mcp (Azure SQL). No DDL/DML.
 *  - FabricProxyWriteClient: ALL writes via fabric-proxy-mcp, LICK-sealed,
 *    fail-closed for required writes.
 *
 * Both are stdlib-only (global fetch, Node >=20) MCP JSON-RPC 2.0 clients that
 * carry correlationId on every call. Endpoints + tokens come from config (Key
 * Vault / Workload Identity), never inline.
 */

import type { CorrelationContext } from "../core/contracts/correlation";
import { CorrelationHeaders } from "../core/contracts/correlation";
import type { LickSeal } from "../core/contracts/events";
import type { FabricWritePort, McpReadPort } from "../core/ports";

interface McpClientConfig {
  readonly url: string;
  /** Bearer token provider (JWT); refreshed per call. */
  readonly tokenProvider: () => Promise<string>;
  readonly timeoutMs?: number;
}

const WRITE_ONLY_REJECT =
  /^\s*(insert|update|delete|merge|drop|alter|create|truncate|grant|revoke|deny|exec|execute)\b/i;

async function mcpCall(
  cfg: McpClientConfig,
  ctx: CorrelationContext,
  tool: string,
  args: Record<string, unknown>,
  extraHeaders: Record<string, string> = {},
): Promise<unknown> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), cfg.timeoutMs ?? 8000);
  try {
    const res = await fetch(cfg.url, {
      method: "POST",
      signal: controller.signal,
      headers: {
        "content-type": "application/json",
        authorization: `Bearer ${await cfg.tokenProvider()}`,
        [CorrelationHeaders.correlationId]: ctx.correlationId,
        ...(ctx.causationId
          ? { [CorrelationHeaders.causationId]: ctx.causationId }
          : {}),
        ...extraHeaders,
      },
      body: JSON.stringify({
        jsonrpc: "2.0",
        id: ctx.correlationId,
        method: "tools/call",
        params: { name: tool, arguments: args },
      }),
    });
    if (!res.ok) {
      throw new Error(`MCP ${tool} HTTP ${res.status}`);
    }
    const json = (await res.json()) as { error?: { message: string }; result?: unknown };
    if (json.error) throw new Error(`MCP ${tool} error: ${json.error.message}`);
    return json.result;
  } finally {
    clearTimeout(timer);
  }
}

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Forward the correlationId as a tool argument (sql-mcp accepts an optional
 * RFC 4122 `correlationId` and logs/routes errors under it). The header is
 * always sent; the argument is only sent when it satisfies the server schema
 * so a non-UUID id can never turn into a validation failure.
 */
function correlationArg(ctx: CorrelationContext): { correlationId?: string } {
  return UUID_RE.test(ctx.correlationId) ? { correlationId: ctx.correlationId } : {};
}

/**
 * Unwrap an sql-mcp `tools/call` result. The server returns MCP content
 * (`{ content: [{ type: "text", text: "<json>" }], isError? }`); a direct
 * JSON object is also accepted. Fail-closed: tool errors and unparseable
 * payloads throw — never an empty/fabricated result.
 */
function unwrapToolPayload(tool: string, result: unknown): Record<string, unknown> {
  if (result === null || typeof result !== "object") {
    throw new Error(`MCP ${tool} returned no result`);
  }
  const r = result as {
    isError?: boolean;
    content?: ReadonlyArray<{ type?: string; text?: string }>;
  };
  if (Array.isArray(r.content)) {
    const text = r.content.find((c) => c?.type === "text" && typeof c.text === "string")?.text;
    let payload: unknown;
    try {
      payload = text === undefined ? undefined : JSON.parse(text);
    } catch {
      payload = undefined;
    }
    if (r.isError) {
      const message =
        payload && typeof payload === "object" && typeof (payload as { message?: unknown }).message === "string"
          ? (payload as { message: string }).message
          : "tool reported an error";
      throw new Error(`MCP ${tool} error: ${message}`);
    }
    if (!payload || typeof payload !== "object") {
      throw new Error(`MCP ${tool} returned an unparseable payload`);
    }
    return payload as Record<string, unknown>;
  }
  if (r.isError) throw new Error(`MCP ${tool} error: tool reported an error`);
  return result as Record<string, unknown>;
}

const READ_HEAD = /^\s*\(*\s*(select|with)\b/i;

/**
 * Read-only Azure SQL client via sql-mcp (replaces the retired postgres-mcp).
 * Defence in depth: SELECT/WITH-only is enforced here AND by the server.
 */
export class SqlMcpReadClient implements McpReadPort {
  constructor(private readonly cfg: McpClientConfig) {}

  async query<T>(
    ctx: CorrelationContext,
    sql: string,
    params: readonly unknown[] = [],
  ): Promise<readonly T[]> {
    // Fail-closed: the read client refuses anything that is not a pure SELECT.
    if (!READ_HEAD.test(sql) || WRITE_ONLY_REJECT.test(sql)) {
      throw new Error("sql-mcp read client rejects non-SELECT statements");
    }
    const tool = "sql.query";
    const payload = unwrapToolPayload(
      tool,
      await mcpCall(this.cfg, ctx, tool, {
        sql,
        params: [...params],
        ...correlationArg(ctx),
      }),
    );
    if (!Array.isArray(payload["rows"])) {
      throw new Error(`MCP ${tool} returned no rows array`);
    }
    // Never hand a silently truncated result set to callers (e.g. evidence
    // packs must not be partial).
    if (payload["truncated"] === true) {
      throw new Error(`MCP ${tool} result truncated at server maxRows`);
    }
    return payload["rows"] as T[];
  }

  async listTables(
    ctx: CorrelationContext,
    schema: string,
  ): Promise<readonly string[]> {
    const tool = "sql.listTables";
    const payload = unwrapToolPayload(
      tool,
      await mcpCall(this.cfg, ctx, tool, { schema, ...correlationArg(ctx) }),
    );
    const tables = payload["tables"];
    if (!Array.isArray(tables)) {
      throw new Error(`MCP ${tool} returned no tables array`);
    }
    // sql-mcp returns `{ table_name, table_type }` rows; accept plain strings too.
    return tables.map((t: unknown) => {
      if (typeof t === "string") return t;
      const name = (t as { table_name?: unknown } | null)?.table_name;
      if (typeof name !== "string") {
        throw new Error(`MCP ${tool} returned a malformed table entry`);
      }
      return name;
    });
  }
}

export class FabricProxyWriteClient implements FabricWritePort {
  constructor(private readonly cfg: McpClientConfig) {}

  async execute(
    ctx: CorrelationContext,
    entity: string,
    operation: "upsert" | "insert" | "update" | "delete",
    payload: Record<string, unknown>,
    seal: LickSeal,
  ): Promise<{ ok: boolean; id?: string; error?: string }> {
    try {
      const result = (await mcpCall(
        this.cfg,
        ctx,
        "fabric.execute",
        { entity, operation, payload },
        {
          // LICK seal travels as headers; fabric-proxy verifies before mutating.
          [CorrelationHeaders.agentId]: seal.agentId,
          [CorrelationHeaders.lickSignature]: seal.signature,
          [CorrelationHeaders.lickTimestamp]: seal.timestamp,
          [CorrelationHeaders.lickNonce]: seal.nonce,
        },
      )) as { ok?: boolean; id?: string };
      return { ok: result.ok ?? true, ...(result.id ? { id: result.id } : {}) };
    } catch (error) {
      // Required writes fail closed — surface the error, never fabricate success.
      return { ok: false, error: String(error) };
    }
  }
}
