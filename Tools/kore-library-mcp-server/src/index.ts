/**
 * kore-library-mcp-server
 *
 * Read-only MCP surface over the OMEGAFINAL Library Factory control plane:
 * catalogs (OMEGAFINAL-LIBRARY/*), the component graph, drift report, gap
 * register, scorecards and certification state produced by
 * Scripts/omegafinal_library_control.py.
 *
 * This server indexes and exposes — it never mutates library state and never
 * becomes an operational source of truth. Mutations go through governed
 * APIs/runbooks.
 *
 * Data root: LIBRARY_ROOT env var (volume mount in cluster), defaulting to
 * the repository OMEGAFINAL-LIBRARY directory for local stdio use.
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import * as fs from 'fs';
import * as path from 'path';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

const SERVICE_NAME = 'kore-library-mcp-server';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const LIBRARY_ROOT =
  process.env['LIBRARY_ROOT'] ??
  path.resolve(__dirname, '..', '..', '..', 'OMEGAFINAL-LIBRARY');
const CONTROL_DIR = path.join(LIBRARY_ROOT, 'control');

type CatalogItem = {
  LibraryItemId?: string;
  Name?: string;
  Type?: string;
  Status?: string;
  CertificationStatus?: string;
  Path?: string;
  [k: string]: unknown;
};
type CatalogFile = { items?: CatalogItem[]; itemCount?: number };

// --- lazy file cache with mtime invalidation -------------------------------
const cache = new Map<string, { mtimeMs: number; data: unknown }>();
function loadJson(file: string): unknown {
  const st = fs.statSync(file);
  const hit = cache.get(file);
  if (hit && hit.mtimeMs === st.mtimeMs) return hit.data;
  const data = JSON.parse(fs.readFileSync(file, 'utf8')) as unknown;
  cache.set(file, { mtimeMs: st.mtimeMs, data });
  return data;
}
function loadJsonSafe(file: string): unknown | null {
  try { return fs.existsSync(file) ? loadJson(file) : null; } catch { return null; }
}

function allItems(): CatalogItem[] {
  if (!fs.existsSync(LIBRARY_ROOT)) return [];
  const out: CatalogItem[] = [];
  for (const dir of fs.readdirSync(LIBRARY_ROOT)) {
    const dp = path.join(LIBRARY_ROOT, dir);
    if (!fs.statSync(dp).isDirectory() || dir === 'control') continue;
    for (const f of fs.readdirSync(dp).filter(x => x.endsWith('.json'))) {
      const c = loadJsonSafe(path.join(dp, f)) as CatalogFile | null;
      if (c?.items) out.push(...c.items);
    }
  }
  return out;
}

const ok = (payload: unknown) => ({
  content: [{ type: 'text' as const, text: JSON.stringify(payload, null, 1) }],
});
const fail = (op: string, cid: string, ctx: Record<string, unknown>, e: unknown) =>
  createToolFailureResult(op, cid, ctx, e);

function findItem(pred: (i: CatalogItem) => boolean): CatalogItem | null {
  return allItems().find(pred) ?? null;
}

type Graph = { nodes: Record<string, { name?: string; type?: string }>; edges: { from: string; to: string; rel?: string }[] };
function loadGraph(): Graph {
  return (loadJsonSafe(path.join(CONTROL_DIR, 'OMEGAFINAL_COMPONENT_GRAPH.json')) as Graph | null)
    ?? { nodes: {}, edges: [] };
}
function nodeIdByName(g: Graph, name: string): string | null {
  const q = name.toLowerCase();
  for (const [id, n] of Object.entries(g.nodes)) {
    if (id.toLowerCase() === q || (n.name ?? '').toLowerCase() === q) return id;
  }
  return null;
}

function buildServer(): McpServer {
  const server = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  server.registerTool('search_library',
    { description: 'Search all OMEGAFINAL library catalogs by name/id substring',
      inputSchema: { query: z.string(), type: z.string().optional(), limit: z.number().optional() } },
    async ({ query, type, limit }) => {
      const cid = uuidv4();
      try {
        const q = query.toLowerCase();
        const items = allItems().filter(i =>
          (!type || i.Type === type) &&
          ((i.Name ?? '').toLowerCase().includes(q) || (i.LibraryItemId ?? '').toLowerCase().includes(q)));
        return ok({ correlationId: cid, matches: items.slice(0, limit ?? 25), total: items.length });
      } catch (e) { return fail('search_library', cid, { query }, e); }
    });

  server.registerTool('get_component',
    { description: 'Fetch a library component by LibraryItemId or Name',
      inputSchema: { idOrName: z.string() } },
    async ({ idOrName }) => {
      const cid = uuidv4();
      try {
        const item = findItem(i => i.LibraryItemId === idOrName || i.Name === idOrName);
        return ok({ correlationId: cid, found: !!item, component: item });
      } catch (e) { return fail('get_component', cid, { idOrName }, e); }
    });

  server.registerTool('get_dependencies',
    { description: 'Upstream or downstream neighbours of a component in OMEGAFINAL_COMPONENT_GRAPH',
      inputSchema: { idOrName: z.string(), direction: z.enum(['upstream', 'downstream']).optional() } },
    async ({ idOrName, direction }) => {
      const cid = uuidv4();
      try {
        const g = loadGraph();
        const id = nodeIdByName(g, idOrName);
        if (!id) return ok({ correlationId: cid, found: false, component: idOrName });
        const dir = direction ?? 'downstream';
        const edges = g.edges.filter(e => (dir === 'downstream' ? e.from : e.to) === id);
        const deps = edges.map(e => {
          const other = dir === 'downstream' ? e.to : e.from;
          return { id: other, rel: e.rel, name: g.nodes[other]?.name, type: g.nodes[other]?.type };
        });
        return ok({ correlationId: cid, found: true, component: { id, ...g.nodes[id] }, direction: dir, dependencies: deps });
      } catch (e) { return fail('get_dependencies', cid, { idOrName }, e); }
    });

  server.registerTool('get_change_impact',
    { description: 'BFS downstream impact set for a component — which items would be affected by a material change',
      inputSchema: { idOrName: z.string(), maxDepth: z.number().optional() } },
    async ({ idOrName, maxDepth }) => {
      const cid = uuidv4();
      try {
        const g = loadGraph();
        const start = nodeIdByName(g, idOrName);
        if (!start) return ok({ correlationId: cid, found: false, component: idOrName });
        const depthCap = maxDepth ?? 5;
        const seen = new Map<string, number>([[start, 0]]);
        let frontier = [start];
        for (let d = 1; d <= depthCap && frontier.length; d += 1) {
          const next: string[] = [];
          for (const n of frontier) {
            for (const e of g.edges.filter(x => x.from === n)) {
              if (!seen.has(e.to)) { seen.set(e.to, d); next.push(e.to); }
            }
          }
          frontier = next;
        }
        const affected = [...seen.entries()].filter(([id]) => id !== start)
          .map(([id, depth]) => ({ id, depth, name: g.nodes[id]?.name, type: g.nodes[id]?.type }));
        return ok({ correlationId: cid, component: start, impactAssessmentCandidate: true, affectedCount: affected.length, affected });
      } catch (e) { return fail('get_change_impact', cid, { idOrName }, e); }
    });

  const getter = (tool: string, type: string) =>
    server.registerTool(tool,
      { description: `Fetch a ${type} library item by id or name`,
        inputSchema: { idOrName: z.string() } },
      async ({ idOrName }) => {
        const cid = uuidv4();
        try {
          const q = idOrName.toLowerCase();
          const item = findItem(i =>
            i.Type === type &&
            ((i.Name ?? '').toLowerCase() === q || (i.LibraryItemId ?? '').toLowerCase() === q ||
             (i.Name ?? '').toLowerCase().includes(q)));
          return ok({ correlationId: cid, found: !!item, item });
        } catch (e) { return fail(tool, cid, { idOrName }, e); }
      });

  getter('get_runbook', 'RUNBOOK');
  getter('get_playbook', 'PLAYBOOK');
  getter('get_training', 'TRAINING');
  getter('get_contract', 'SMART_CONTRACT');
  getter('get_trigger', 'KRPT_TRIGGER');

  server.registerTool('get_certification',
    { description: 'Certification status for a component, incl. REVIEW_REQUIRED invalidations from drift',
      inputSchema: { idOrName: z.string() } },
    async ({ idOrName }) => {
      const cid = uuidv4();
      try {
        const item = findItem(i => i.LibraryItemId === idOrName || i.Name === idOrName);
        const gaps = (loadJsonSafe(path.join(CONTROL_DIR, 'gap-register.json')) as { items?: unknown[] } | null)?.items ?? [];
        const certGap = (gaps as { subject?: string; kind?: string }[])
          .filter(gap => (gap.subject ?? '') === (item?.LibraryItemId ?? idOrName) && (gap.kind ?? '').includes('CERT'));
        return ok({ correlationId: cid, found: !!item, certification: item?.CertificationStatus ?? 'UNKNOWN', certGaps: certGap });
      } catch (e) { return fail('get_certification', cid, { idOrName }, e); }
    });

  server.registerTool('get_gap',
    { description: 'Gap register entries, optionally filtered by severity (HIGH/MEDIUM/LOW)',
      inputSchema: { severity: z.string().optional(), limit: z.number().optional() } },
    async ({ severity, limit }) => {
      const cid = uuidv4();
      try {
        const reg = loadJsonSafe(path.join(CONTROL_DIR, 'gap-register.json')) as { items?: { severity?: string }[] } | null;
        let items = reg?.items ?? [];
        if (severity) items = items.filter(i => (i.severity ?? '').toUpperCase() === severity.toUpperCase());
        return ok({ correlationId: cid, total: items.length, items: items.slice(0, limit ?? 50) });
      } catch (e) { return fail('get_gap', cid, { severity }, e); }
    });

  server.registerTool('get_drift',
    { description: 'Current drift report (declared vs actual library state)',
      inputSchema: { limit: z.number().optional() } },
    async ({ limit }) => {
      const cid = uuidv4();
      try {
        const drift = loadJsonSafe(path.join(CONTROL_DIR, 'drift-report.json')) as { drift?: unknown[] } | null;
        const items = drift?.drift ?? [];
        return ok({ correlationId: cid, total: items.length, items: items.slice(0, limit ?? 50) });
      } catch (e) { return fail('get_drift', cid, {}, e); }
    });

  server.registerTool('get_scorecards',
    { description: 'OMEGAFINAL factual scorecards (coverage, certification, ownership, drift, gaps)',
      inputSchema: {} },
    async () => {
      const cid = uuidv4();
      try {
        return ok({ correlationId: cid, scorecards: loadJsonSafe(path.join(CONTROL_DIR, 'scorecards.json')) });
      } catch (e) { return fail('get_scorecards', cid, {}, e); }
    });

  // --- Continental Bridge read surface (read-only; mutations via KORS-gated runbooks) ---
  const BRIDGES_DIR = path.join(LIBRARY_ROOT, '27_BRIDGES');
  const bridgeFile = (f: string) => loadJsonSafe(path.join(BRIDGES_DIR, f));

  server.registerTool('get_bridge_registry',
    { description: 'OMEGAFINAL bridge registry — every discovered/classified bridge with status + evidence',
      inputSchema: { bridgeId: z.string().optional() } },
    async ({ bridgeId }) => {
      const cid = uuidv4();
      try {
        const reg = bridgeFile('OMEGAFINAL_BRIDGE_REGISTRY.json') as { bridges?: { bridgeId?: string; name?: string }[] } | null;
        const bridges = reg?.bridges ?? [];
        const items = bridgeId
          ? bridges.filter(b => (b.bridgeId ?? '').toLowerCase() === bridgeId.toLowerCase()
              || (b.name ?? '').toLowerCase().includes(bridgeId.toLowerCase()))
          : bridges;
        return ok({ correlationId: cid, configured: !!reg, total: bridges.length, bridges: items });
      } catch (e) { return fail('get_bridge_registry', cid, { bridgeId }, e); }
    });

  server.registerTool('get_bridge_health',
    { description: 'Bridge estate health — counts by status, unhealthy/missing/blocked bridges',
      inputSchema: {} },
    async () => {
      const cid = uuidv4();
      try {
        const reg = bridgeFile('OMEGAFINAL_BRIDGE_REGISTRY.json') as { bridges?: { status?: string }[] } | null;
        const gaps = bridgeFile('BRIDGE_GAP_ANALYSIS.json');
        const counts: Record<string, number> = {};
        for (const b of reg?.bridges ?? []) counts[b.status ?? 'UNKNOWN'] = (counts[b.status ?? 'UNKNOWN'] ?? 0) + 1;
        return ok({ correlationId: cid, configured: !!reg, statusCounts: counts, gaps });
      } catch (e) { return fail('get_bridge_health', cid, {}, e); }
    });

  server.registerTool('get_bridge_topology',
    { description: 'Continental Bridge master topology: regions -> countries -> institutions -> deployed bridge workloads',
      inputSchema: { region: z.string().optional() } },
    async ({ region }) => {
      const cid = uuidv4();
      try {
        const topo = bridgeFile('CONTINENTAL_BRIDGE_MASTER_TOPOLOGY.json') as { regions?: { region?: string }[] } | null;
        if (!topo) return ok({ correlationId: cid, configured: false });
        if (region) {
          const r = (topo.regions ?? []).find(x => (x.region ?? '').toUpperCase() === region.toUpperCase());
          return ok({ correlationId: cid, configured: true, region: r ?? null });
        }
        return ok({ correlationId: cid, configured: true, topology: topo });
      } catch (e) { return fail('get_bridge_topology', cid, { region }, e); }
    });

  server.registerTool('get_bridge_catalog',
    { description: 'Fetch a bridge catalog: banks | nodes | agents | routes | connectors | events | ledger | readiness',
      inputSchema: { catalog: z.enum(['banks', 'nodes', 'agents', 'routes', 'connectors', 'events', 'ledger', 'readiness']) } },
    async ({ catalog }) => {
      const cid = uuidv4();
      const map: Record<string, string> = {
        banks: 'CONTINENTAL_BRIDGE_BANK_CATALOG.json',
        nodes: 'CONTINENTAL_BRIDGE_NODE_CATALOG.json',
        agents: 'CONTINENTAL_BRIDGE_AGENT_CATALOG.json',
        routes: 'CONTINENTAL_BRIDGE_ROUTE_CATALOG.json',
        connectors: 'CONTINENTAL_BRIDGE_CONNECTOR_CATALOG.json',
        events: 'CONTINENTAL_BRIDGE_EVENT_CATALOG.json',
        ledger: 'CONTINENTAL_BRIDGE_LEDGER_MAP.json',
        readiness: 'BRIDGE_READINESS_MATRIX.json',
      };
      try {
        const data = bridgeFile(map[catalog]!);
        const len = Array.isArray(data) ? data.length : (data ? Object.keys(data).length : 0);
        return ok({ correlationId: cid, catalog, configured: data !== null, count: len, data });
      } catch (e) { return fail('get_bridge_catalog', cid, { catalog }, e); }
    });

  server.registerTool('get_bridge_route',
    { description: 'Look up registered nostro/settlement routes, optionally to a specific bank code',
      inputSchema: { destination: z.string().optional() } },
    async ({ destination }) => {
      const cid = uuidv4();
      try {
        const routes = (bridgeFile('CONTINENTAL_BRIDGE_ROUTE_CATALOG.json') as { destination?: string }[] | null) ?? [];
        const hits = destination
          ? routes.filter(r => (r.destination ?? '').toUpperCase() === destination.toUpperCase())
          : routes;
        return ok({ correlationId: cid, destination: destination ?? 'ANY', candidates: hits.length, routes: hits });
      } catch (e) { return fail('get_bridge_route', cid, { destination }, e); }
    });

  return server;
}

// --- transports ------------------------------------------------------------
const stateful = new Map<string, { server: McpServer; transport: StreamableHTTPServerTransport }>();

const app = express();
app.use(express.json());
app.get('/health', (_req: Request, res: Response) => {
  const catalogs = fs.existsSync(LIBRARY_ROOT)
    ? fs.readdirSync(LIBRARY_ROOT).filter(d => fs.statSync(path.join(LIBRARY_ROOT, d)).isDirectory()).length
    : 0;
  res.json({ service: SERVICE_NAME, status: 'ok', libraryRoot: LIBRARY_ROOT, catalogs });
});
app.all('/mcp', async (req: Request, res: Response) => {
  const sessionId = req.headers['mcp-session-id'] as string | undefined;
  try {
    if (sessionId && stateful.has(sessionId)) {
      await stateful.get(sessionId)!.transport.handleRequest(req, res, req.body);
      return;
    }
    const server = buildServer();
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4() });
    await server.connect(transport);
    await transport.handleRequest(req, res, req.body);
    const sid = transport.sessionId;
    if (sid) stateful.set(sid, { server, transport });
  } catch (e) {
    if (!res.headersSent) res.status(500).json({ error: String(e) });
  }
});

async function main(): Promise<void> {
  if (process.env['MCP_TRANSPORT'] === 'stdio') {
    const server = buildServer();
    await server.connect(new StdioServerTransport());
    return;
  }
  app.listen(PORT, () => {
    console.log(`${SERVICE_NAME} listening on :${PORT} (libraryRoot=${LIBRARY_ROOT})`);
  });
}

main().catch(e => {
  console.error(`${SERVICE_NAME} fatal`, e);
  process.exit(1);
});
