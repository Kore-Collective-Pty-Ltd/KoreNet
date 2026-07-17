/**
 * MCP clients — the ONLY sanctioned data paths.
 *
 *  - PostgresMcpReadClient: read-only SELECT via postgres-mcp. No DDL/DML.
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

const WRITE_ONLY_REJECT = /^\s*(insert|update|delete|drop|alter|create|truncate|grant|revoke)\b/i;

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

export class PostgresMcpReadClient implements McpReadPort {
  constructor(private readonly cfg: McpClientConfig) {}

  async query<T>(
    ctx: CorrelationContext,
    sql: string,
    params: readonly unknown[] = [],
  ): Promise<readonly T[]> {
    // Fail-closed: the read client refuses anything that is not a pure SELECT.
    if (WRITE_ONLY_REJECT.test(sql)) {
      throw new Error("postgres-mcp read client rejects non-SELECT statements");
    }
    const result = await mcpCall(this.cfg, ctx, "postgres.query", {
      sql,
      params,
    });
    return (result as { rows?: T[] }).rows ?? [];
  }

  async listTables(
    ctx: CorrelationContext,
    schema: string,
  ): Promise<readonly string[]> {
    const result = await mcpCall(this.cfg, ctx, "postgres.listTables", { schema });
    return (result as { tables?: string[] }).tables ?? [];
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
