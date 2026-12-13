/**
 * Read-only data access via the SQL MCP server (sql-mcp / mcp-sql) ONLY.
 *
 * The retired postgres-mcp (mcp-postgres Deployment/Service) no longer exists;
 * Azure SQL is reached exclusively through sql-mcp's `sql.query` tool, which is
 * registered under both its compliant dot-free name (`sql_query`) and the
 * dotted alias. We call the compliant name — it is always registered.
 *
 * This server never opens a database connection itself. The guard below is a
 * defence-in-depth mirror of sql-mcp's own read-only guard: anything other than
 * a single SELECT / WITH statement is rejected before it leaves the process
 * (fail-closed). Result rows are passed through untouched — no numeric
 * coercion, rounding or re-formatting is applied here.
 */

import { mcpToolCall } from './mcpClient.js';

/** Tool name on sql-mcp (Tools/mcp-sql-server — `sql.query`, dot-free form). */
export const SQL_MCP_QUERY_TOOL = 'sql_query';

/** Upper bound accepted by sql-mcp `sql.query` maxRows (HARD_MAX_ROWS). */
export const SQL_MCP_MAX_ROWS = 5000;

const FORBIDDEN_SQL =
  /\b(INSERT|UPDATE|DELETE|MERGE|UPSERT|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|DENY|COMMENT|CALL|DO|COPY|VACUUM|ANALYZE|REINDEX|REFRESH|LOCK|SET|RESET|PREPARE|EXEC|EXECUTE|DEALLOCATE|LISTEN|NOTIFY|SECURITY|FUNCTION|PROCEDURE|INTO|OPENROWSET|OPENQUERY|OPENDATASOURCE|BULK|BACKUP|RESTORE|DBCC|SHUTDOWN|KILL|WAITFOR|RECONFIGURE)\b/i;

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export type SqlParam = string | number | boolean | null;

/** Validate a query is a single read-only SELECT / WITH statement. Throws otherwise. */
export function assertReadOnlySql(sql: string): string {
  const trimmed = sql.trim().replace(/;\s*$/, '');
  if (!trimmed) throw new Error('sql is required');
  if (trimmed.includes(';')) throw new Error('Only a single statement is permitted (no semicolons)');
  const head = trimmed.replace(/^\(+/, '').trimStart().slice(0, 6).toUpperCase();
  if (!(head.startsWith('SELECT') || head.startsWith('WITH'))) throw new Error('Only SELECT / WITH read queries are permitted');
  if (FORBIDDEN_SQL.test(trimmed)) throw new Error('Query contains a forbidden write/DDL keyword; this server is read-only');
  return trimmed;
}

export interface SqlReadRequest {
  sqlMcpUrl: string | undefined;
  sql: string;
  params: SqlParam[];
  maxRows: number;
  correlationId: string;
  timeoutMs: number;
}

/** Build the exact `tools/call` arguments sent to sql-mcp `sql.query`. */
export function buildSqlQueryArgs(sql: string, params: SqlParam[], maxRows: number, correlationId: string): Record<string, unknown> {
  if (!Number.isInteger(maxRows) || maxRows < 1 || maxRows > SQL_MCP_MAX_ROWS) {
    throw new Error(`maxRows must be an integer between 1 and ${SQL_MCP_MAX_ROWS}`);
  }
  const args: Record<string, unknown> = { sql: assertReadOnlySql(sql), params, maxRows };
  // sql-mcp validates correlationId as a UUID; a non-UUID id is still carried
  // end-to-end in the x-correlation-id header by mcpToolCall.
  if (UUID_RE.test(correlationId)) args['correlationId'] = correlationId;
  return args;
}

/** Execute a read-only query through sql-mcp. Fails closed if sql-mcp is not configured. */
export async function sqlReadViaMcp(req: SqlReadRequest, call: typeof mcpToolCall = mcpToolCall): Promise<unknown> {
  if (!req.sqlMcpUrl) throw new Error('SQL_MCP_URL not configured — reads route through sql-mcp only (fail-closed)');
  const args = buildSqlQueryArgs(req.sql, req.params, req.maxRows, req.correlationId);
  return call({
    baseUrl: req.sqlMcpUrl,
    toolName: SQL_MCP_QUERY_TOOL,
    args,
    correlationId: req.correlationId,
    timeoutMs: req.timeoutMs,
  });
}
