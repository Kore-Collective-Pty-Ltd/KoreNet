import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { z } from 'zod';

// The caller selects a report, never a query, endpoint, table or column.
export const reports = {
  pipeline: `SELECT s.stage_type AS stageType, d.status AS dealStatus, COUNT(*) AS records,
    MAX(d.updated_at) AS latest FROM crm.crm_pipeline_deals d
    LEFT JOIN crm.crm_pipeline_stages s ON s.id=d.stage_id
    GROUP BY s.stage_type,d.status ORDER BY s.stage_type,d.status`,
  links: `SELECT corridor_id AS code,corridor_status AS status,settlement_type AS settlementType,updated_at AS latest
    FROM crm.crm_corridor_links WHERE (@p1=N'' OR corridor_id=@p1) ORDER BY corridor_id`,
  corridors: `SELECT c.corridor_code AS code,c.currency,c.status,c.is_protected AS protectedRoute,
    CASE WHEN EXISTS(SELECT 1 FROM fabric.prohibited_corridors p
      WHERE p.corridor_code=c.corridor_code AND p.is_active=1) THEN 1 ELSE 0 END AS prohibited,
    c.updated_at AS latest FROM fabric.corridors c
    WHERE (@p1=N'' OR c.corridor_code=@p1) ORDER BY c.corridor_code`,
  positions: `SELECT 'CRM_NOSTRO' AS source,currency,status,COUNT(*) AS records,MAX(updated_at) AS latest
    FROM crm.crm_nostro_accounts WHERE (@p1=N'' OR currency=@p1) GROUP BY currency,status
    UNION ALL SELECT 'CRM_VOSTRO',currency,status,COUNT(*),MAX(updated_at)
    FROM crm.crm_vostro_accounts WHERE (@p1=N'' OR currency=@p1) GROUP BY currency,status
    UNION ALL SELECT 'FABRIC_NOSTRO',currency,status,COUNT(*),MAX(updated_at)
    FROM fabric.nostro_accounts WHERE (@p1=N'' OR currency=@p1) GROUP BY currency,status
    ORDER BY source,currency,status`,
  reconciliation: `SELECT Currency AS currency,MatchStatus AS matchStatus,COUNT(*) AS records,
    SUM(CASE WHEN NULLIF(TRIM(NostroReference),N'') IS NULL THEN 1 ELSE 0 END) AS missingNostro,
    SUM(CASE WHEN NULLIF(TRIM(VostroReference),N'') IS NULL THEN 1 ELSE 0 END) AS missingVostro,
    MAX(RecordedAt) AS latest FROM settlement.NostroReconciliation
    WHERE (@p1=N'' OR Currency=@p1) GROUP BY Currency,MatchStatus ORDER BY Currency,MatchStatus`,
  classify: `SELECT COUNT(*) AS eligible FROM fabric.BankAccountPairings
    WHERE NULLIF(TRIM(COALESCE(CollateralAccountType,N'')),N'') IS NULL AND IsNostroAccount=1`,
} as const;

const count = z.number().int().nonnegative();
const label = z.string().max(100).nullable();
const summary = { records: count, latest: label };
const schemas = {
  pipeline: z.object({ stageType: label, dealStatus: label, ...summary }),
  links: z.object({ code: z.string(), status: label, settlementType: label, latest: label }),
  corridors: z.object({ code: z.string(), currency: label, status: label,
    protectedRoute: z.boolean().nullable(), latest: label, prohibited: z.union([z.literal(0), z.literal(1)]) }),
  positions: z.object({ source: z.enum(['CRM_NOSTRO', 'CRM_VOSTRO', 'FABRIC_NOSTRO']), currency: label, status: label, ...summary }),
  reconciliation: z.object({ currency: label, matchStatus: label, missingNostro: count, missingVostro: count, ...summary }),
  classify: z.object({ eligible: count }),
};
type Report = keyof typeof reports;

export function parseReport<K extends Report>(key: K, correlationId: string, response: unknown) {
  const body = z.object({ isError: z.literal(false).optional(),
    content: z.tuple([z.object({ type: z.literal('text'), text: z.string() })]) }).parse(response);
  const result = z.object({ correlationId: z.literal(correlationId), truncated: z.literal(false),
    rowCount: count.max(250), rows: z.array(z.unknown()).max(250) }).parse(JSON.parse(body.content[0].text));
  if (result.rows.length !== result.rowCount) throw new Error('Incomplete report');
  return result.rows.map(row => schemas[key].parse(row)) as z.output<(typeof schemas)[K]>[];
}

export async function report<K extends Report>(key: K, correlationId: string, filter = '') {
  const client = new Client({ name: 'bob-administration-reports', version: '1.0.0' });
  const transport = new StreamableHTTPClientTransport(
    new URL('http://mcp-sql.korenet-copilot.svc.cluster.local:8080/mcp'),
    { fetch: (input, init) => fetch(input, { ...init, redirect: 'error',
      signal: init?.signal ?? AbortSignal.timeout(15000) }) });
  try {
    await client.connect(transport, { timeout: 15000 });
    const args = { sql: reports[key], params: reports[key].includes('@p1') ? [filter] : [], maxRows: 250, correlationId };
    return parseReport(key, correlationId, await client.callTool(
      { name: 'sql_query', arguments: args }, undefined, { timeout: 20000 }));
  } finally {
    if (transport.sessionId) await transport.terminateSession().catch(() => undefined);
    await client.close();
  }
}
