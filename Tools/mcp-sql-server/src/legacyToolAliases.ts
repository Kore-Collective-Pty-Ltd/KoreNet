/**
 * Read-only compatibility aliases for the retired PostgreSQL MCP tool names.
 *
 * Context (epic #7978, "replace PostgreSQL with Azure SQL"): the
 * `mcp-postgres.korenet.cloud` ingress is being repointed at this server. Callers
 * that still use the retired tool names (`postgres.query`, `postgres_query`, ...)
 * would otherwise get "tool not found". Each alias is bound to the SAME handler
 * as its canonical `sql.*` tool, so it inherits the identical read-only
 * validation (`assertReadOnlySql`) and always-rollback transaction. No alias adds
 * a capability.
 *
 * The allowlist is explicit (not prefix-derived) so a future `sql.*` tool can
 * never acquire a legacy alias implicitly. Dialect note: the backend is Azure SQL
 * (T-SQL). Legacy `$n` placeholders are still bound, but PostgreSQL-only syntax
 * (`LIMIT`, `::` casts, `pg_catalog`) fails closed with a SQL error. The default
 * schema is `dbo`, not `public`. Retire these aliases once callers have moved to
 * `sql.*`.
 */

export const LEGACY_POSTGRES_TOOL_ALIASES: Readonly<Record<string, readonly string[]>> = Object.freeze({
  'sql.query': Object.freeze(['postgres.query', 'postgres_query']),
  'sql.listSchemas': Object.freeze(['postgres.listSchemas', 'postgres_listSchemas']),
  'sql.listTables': Object.freeze(['postgres.listTables', 'postgres_listTables']),
  'sql.describeTable': Object.freeze(['postgres.describeTable', 'postgres_describeTable']),
});

/** Legacy alias names for a canonical tool name; empty when none are allowlisted. */
export function legacyAliasesFor(canonicalToolName: string): readonly string[] {
  return Object.prototype.hasOwnProperty.call(LEGACY_POSTGRES_TOOL_ALIASES, canonicalToolName)
    ? LEGACY_POSTGRES_TOOL_ALIASES[canonicalToolName]
    : [];
}

export type LegacyAliasInvokeHook = (alias: string, canonicalToolName: string, args: unknown) => void;

/**
 * Build the `McpServer.tool(...)` argument tail for a legacy alias from the
 * canonical registration tail `[description, paramsSchema, handler]`:
 *  - the description is prefixed so `tools/list` documents the alias, and
 *  - the handler is wrapped to report alias usage, then delegates unchanged.
 * Schema and handler semantics are untouched.
 */
export function buildLegacyAliasArgs(
  alias: string,
  canonicalToolName: string,
  rest: readonly unknown[],
  onInvoke: LegacyAliasInvokeHook,
): unknown[] {
  const out = [...rest];
  if (typeof out[0] === 'string') {
    out[0] = `[Read-only compatibility alias for ${canonicalToolName}; retired PostgreSQL MCP tool name. Backend is Azure SQL (T-SQL).] ${out[0]}`;
  }
  const last = out.length - 1;
  const handler = out[last];
  if (typeof handler === 'function') {
    out[last] = (...args: unknown[]): unknown => {
      try {
        onInvoke(alias, canonicalToolName, args[0]);
      } catch {
        // Usage telemetry must never block the read path.
      }
      return (handler as (...a: unknown[]) => unknown)(...args);
    };
  }
  return out;
}
