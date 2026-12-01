/**
 * SqlMcpReadClient — read-only sql-mcp (Azure SQL) client. Global fetch is
 * mocked; no network, no real endpoint.
 */

import type { CorrelationContext } from "../../src/core/contracts/correlation";
import { CorrelationHeaders } from "../../src/core/contracts/correlation";
import { SqlMcpReadClient } from "../../src/infrastructure/mcpClients";

const CORRELATION_ID = "3f2b8c1e-4d5a-4b6c-8d7e-9f0a1b2c3d4e";
const ctx: CorrelationContext = {
  correlationId: CORRELATION_ID,
  actorRole: "system",
  initiatedAt: "2026-12-02T00:00:00.000Z",
};

interface CapturedCall {
  url: string;
  headers: Record<string, string>;
  body: { method: string; id: string; params: { name: string; arguments: Record<string, unknown> } };
}

function mockFetch(result: unknown, init: { ok?: boolean; status?: number; error?: string } = {}) {
  const calls: CapturedCall[] = [];
  const fn = jest.fn(async (url: string, req: { headers: Record<string, string>; body: string }) => {
    calls.push({ url, headers: req.headers, body: JSON.parse(req.body) });
    return {
      ok: init.ok ?? true,
      status: init.status ?? 200,
      json: async () =>
        init.error ? { jsonrpc: "2.0", error: { message: init.error } } : { jsonrpc: "2.0", result },
    };
  });
  (globalThis as { fetch: unknown }).fetch = fn;
  return calls;
}

function textContent(payload: unknown, isError = false) {
  return { ...(isError ? { isError: true } : {}), content: [{ type: "text", text: JSON.stringify(payload) }] };
}

const client = () =>
  new SqlMcpReadClient({ url: "https://mcp-sql.test/mcp", tokenProvider: async () => "test-token" });

describe("SqlMcpReadClient", () => {
  const originalFetch = globalThis.fetch;
  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it("calls sql.query with sql, params and correlationId; unwraps MCP text content", async () => {
    const calls = mockFetch(
      textContent({ correlationId: CORRELATION_ID, rows: [{ id: 1 }], rowCount: 1, fields: ["id"], truncated: false }),
    );
    const rows = await client().query<{ id: number }>(ctx, "select id from dbo.t where k = @p1", ["a"]);
    expect(rows).toEqual([{ id: 1 }]);
    expect(calls).toHaveLength(1);
    const call = calls[0]!;
    expect(call.body.method).toBe("tools/call");
    expect(call.body.params.name).toBe("sql.query");
    expect(call.body.params.arguments).toEqual({
      sql: "select id from dbo.t where k = @p1",
      params: ["a"],
      correlationId: CORRELATION_ID,
    });
    expect(call.headers[CorrelationHeaders.correlationId]).toBe(CORRELATION_ID);
    expect(call.headers["authorization"]).toBe("Bearer test-token");
  });

  it("accepts WITH (CTE) reads", async () => {
    mockFetch(textContent({ rows: [], truncated: false }));
    await expect(client().query(ctx, "WITH x AS (SELECT 1 AS a) SELECT a FROM x")).resolves.toEqual([]);
  });

  it.each([
    "insert into dbo.t values (1)",
    "UPDATE dbo.t SET a = 1",
    "delete from dbo.t",
    "MERGE dbo.t AS t USING s ON 1=1 WHEN MATCHED THEN DELETE",
    "exec sp_who",
    "drop table dbo.t",
  ])("rejects non-SELECT statement without calling the server: %s", async (sql) => {
    const calls = mockFetch(textContent({ rows: [] }));
    await expect(client().query(ctx, sql)).rejects.toThrow(/rejects non-SELECT/);
    expect(calls).toHaveLength(0);
  });

  it("fails closed on an MCP tool error result", async () => {
    mockFetch(textContent({ success: false, message: "Login failed" }, true));
    await expect(client().query(ctx, "select 1")).rejects.toThrow(/sql\.query error: Login failed/);
  });

  it("fails closed on a JSON-RPC error", async () => {
    mockFetch(undefined, { error: "boom" });
    await expect(client().query(ctx, "select 1")).rejects.toThrow(/sql\.query error: boom/);
  });

  it("fails closed on HTTP failure", async () => {
    mockFetch(undefined, { ok: false, status: 503 });
    await expect(client().query(ctx, "select 1")).rejects.toThrow(/HTTP 503/);
  });

  it("fails closed on a payload with no rows array", async () => {
    mockFetch(textContent({ correlationId: CORRELATION_ID }));
    await expect(client().query(ctx, "select 1")).rejects.toThrow(/no rows array/);
  });

  it("fails closed on a truncated result set", async () => {
    mockFetch(textContent({ rows: [{ a: 1 }], truncated: true }));
    await expect(client().query(ctx, "select a from dbo.t")).rejects.toThrow(/truncated/);
  });

  it("omits the correlationId argument when it is not a UUID (header still sent)", async () => {
    const calls = mockFetch(textContent({ rows: [] }));
    await client().query({ ...ctx, correlationId: "not-a-uuid" }, "select 1");
    expect(calls[0]!.body.params.arguments).not.toHaveProperty("correlationId");
    expect(calls[0]!.headers[CorrelationHeaders.correlationId]).toBe("not-a-uuid");
  });

  it("listTables calls sql.listTables and maps table_name rows to names", async () => {
    const calls = mockFetch(
      textContent({
        correlationId: CORRELATION_ID,
        schema: "compliance",
        tables: [
          { table_name: "case_artefacts", table_type: "BASE TABLE" },
          { table_name: "v_cases", table_type: "VIEW" },
        ],
      }),
    );
    await expect(client().listTables(ctx, "compliance")).resolves.toEqual(["case_artefacts", "v_cases"]);
    expect(calls[0]!.body.params.name).toBe("sql.listTables");
    expect(calls[0]!.body.params.arguments).toEqual({ schema: "compliance", correlationId: CORRELATION_ID });
  });

  it("listTables fails closed on a malformed payload", async () => {
    mockFetch(textContent({ schema: "dbo" }));
    await expect(client().listTables(ctx, "dbo")).rejects.toThrow(/no tables array/);
  });
});
