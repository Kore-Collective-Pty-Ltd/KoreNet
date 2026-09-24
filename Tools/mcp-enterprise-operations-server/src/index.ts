/** Read-only enterprise operations visibility. No mutation routes are exposed. */
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { isInitializeRequest } from '@modelcontextprotocol/sdk/types.js';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';
import { createToolFailureResult } from './toolFailureResult.js';

type Session = { server: McpServer; transport: StreamableHTTPServerTransport };
const PRIMARY = (process.env['OPS_API_PRIMARY_URL'] ?? 'http://korenet-akskoreneet-unified-account-view.korenet.svc.cluster.local:80').replace(/\/+$/, '');
const FALLBACKS = (process.env['OPS_API_FALLBACK_URLS'] ?? 'https://api.korenet.cloud').split(',').map(v => v.trim().replace(/\/+$/, '')).filter(Boolean);
const TOKEN = process.env['OPS_API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';
const TIMEOUT = Number(process.env['OPS_HTTP_TIMEOUT_MS'] ?? '12000');

const VIEWS = {
  incidents_dashboard: '/api/v1/incidents/dashboard',
  incidents: '/api/v1/incidents',
  compliance_cases_dashboard: '/api/v1/compliance-cases/dashboard',
  compliance_cases: '/api/v1/compliance-cases',
  watchdog_metrics: '/api/Watchdog/metrics',
  gbcc_health: '/api/v1/gbcc/health',
  gbcc_metrics: '/api/v1/gbcc/metrics',
  gbcc_ops_tile: '/api/gbcc/ops/tile',
  gbcc_ops_status: '/api/gbcc/ops/status',
  sentinel_dashboard: '/api/v1/sentinel/dashboard',
  sentinel_threats: '/api/v1/sentinel/threats',
  crm_dashboard: '/api/v1/crm/dashboard',
  crm_contacts: '/api/v1/crm/contacts',
  trade_finance_dashboard: '/api/v1/trade-finance/usance-lcs/dashboard',
  transaction_search_dashboard: '/api/v1/transaction-search/dashboard',
  pipeline_dashboard: '/api/v1/pipeline/dashboard',
  pipeline_executions: '/api/v1/pipeline/executions',
  governance_agents: '/api/v1/fleet/governance/agents',
  compliance_risk_distribution: '/api/v1/compliance-dashboard/risk-distribution',
  tenant_risk_dashboard: '/api/v1/tenant-risk-profile/dashboard',
} as const;
type View = keyof typeof VIEWS;
const ViewEnum = z.enum(Object.keys(VIEWS) as [View, ...View[]]);
const DomainEnum = z.enum(['incident','case','gbcc','kors','pnr','koreops','gba','sentinel','watchdog','crm','ncd','trade','search','pipeline','governance','compliance','risk','legal','esim','inspector']);

function log(severity: string, correlationId: string, message: string, data?: unknown) { process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: 'mcp-enterprise-operations-server', severity, correlationId, message, data }) + '\n'); }
function out(ok: boolean, correlationId: string, data: unknown, isError = false) { return { ...(isError ? { isError: true as const } : {}), content: [{ type: 'text' as const, text: JSON.stringify({ ok, correlationId, data }, null, 2) }] }; }

async function get(path: string, correlationId: string) {
  const attempts: unknown[] = [];
  for (const base of [PRIMARY, ...FALLBACKS]) {
    const ac = new AbortController(); const timer = setTimeout(() => ac.abort(), TIMEOUT);
    try {
      const headers: Record<string,string> = { Accept: 'application/json', 'X-Correlation-Id': correlationId };
      if (TOKEN) headers.Authorization = `Bearer ${TOKEN}`;
      const r = await fetch(base + path, { method: 'GET', headers, signal: ac.signal });
      const text = await r.text(); let body: unknown = text; try { body = text ? JSON.parse(text) : null; } catch {}
      if (r.ok) return { base, status: r.status, body };
      attempts.push({ base, status: r.status, body: typeof body === 'string' ? body.slice(0,300) : body });
      if (r.status === 401 || r.status === 403) break;
    } catch (e) { attempts.push({ base, error: e instanceof Error ? e.message : String(e) }); }
    finally { clearTimeout(timer); }
  }
  throw new Error(JSON.stringify({ path, attempts }));
}

async function catalog(domain: string, correlationId: string) {
  const live = await get('/openapi.json', correlationId);
  const doc = live.body as { paths?: Record<string,Record<string,unknown>> };
  if (!doc.paths) throw new Error('OpenAPI paths unavailable');
  const terms: Record<string,string[]> = { case:['case'], gbcc:['gbcc'], kors:['kors'], pnr:['pnr'], koreops:['koreops'], gba:['gba'], watchdog:['watchdog'], ncd:['ncd'], trade:['trade'], legal:['legal','jurist'], esim:['esim'], inspector:['inspector'], incident:['incident'], sentinel:['sentinel'], crm:['crm'], search:['search'], pipeline:['pipeline'], governance:['governance'], compliance:['compliance'], risk:['risk'] };
  const matches = Object.entries(doc.paths).filter(([p]) => (terms[domain] ?? [domain]).some(t => p.toLowerCase().includes(t))).flatMap(([path,ops]) => Object.keys(ops).filter(m => m.toLowerCase() === 'get').map(() => ({ method:'GET', path }))).slice(0,300);
  return { domain, source: live.base, count: matches.length, routes: matches, discovered: matches.length > 0 };
}

function server() {
  const m = new McpServer({ name: 'mcp-enterprise-operations-server', version: '1.0.0' });
  const tool = m.tool.bind(m) as unknown as (n:string,d:string,s:Record<string,unknown>,h:(i:Record<string,unknown>)=>Promise<unknown>)=>void;
  tool('operations_getView','Read a whitelisted incidents, cases, Sentinel, CRM, trade, search, pipeline, governance, compliance, or risk view.', { view: ViewEnum, correlationId: z.string().uuid().optional() }, async raw => { const i=z.object({view:ViewEnum,correlationId:z.string().uuid().optional()}).parse(raw); const c=i.correlationId??uuidv4(); try{return out(true,c,{view:i.view,...await get(VIEWS[i.view],c)});}catch(e){log('HIGH',c,'operations.getView unavailable',{view:i.view});return createToolFailureResult('operations.getView',c,{ok:false,data:{view:i.view,reason:e instanceof Error?e.message:String(e),errorTopic:'korenet-infrastructure-errors'}},e);} });
  tool('operations_discoverDomain','Discover live read-only routes for an operational desk/domain. Empty results are reported accurately.', { domain: DomainEnum, correlationId: z.string().uuid().optional() }, async raw => { const i=z.object({domain:DomainEnum,correlationId:z.string().uuid().optional()}).parse(raw); const c=i.correlationId??uuidv4(); try{return out(true,c,await catalog(i.domain,c));}catch(e){return createToolFailureResult('operations.discoverDomain',c,{ok:false,data:{domain:i.domain,reason:e instanceof Error?e.message:String(e)}},e);} });
  tool('operations_getHealth','Report enterprise operations MCP health and failover posture.', {}, async()=>{const c=uuidv4();return out(true,c,{status:'ok',service:'mcp-enterprise-operations-server',primary:PRIMARY,fallbacks:FALLBACKS,bearerConfigured:Boolean(TOKEN),readOnly:true});});
  return m;
}

async function handle(sessions:Map<string,Session>,req:Request,res:Response){const sid=req.headers['mcp-session-id'] as string|undefined;let s=sid?sessions.get(sid):undefined;if(!s&&!sid&&req.method==='POST'&&isInitializeRequest(req.body)){const srv=server();const t:StreamableHTTPServerTransport=new StreamableHTTPServerTransport({sessionIdGenerator:()=>uuidv4(),onsessioninitialized:(id:string):void=>{sessions.set(id,{server:srv,transport:t});}});t.onclose=()=>{if(t.sessionId)sessions.delete(t.sessionId);};await srv.connect(t);s={server:srv,transport:t};}else if(!s){res.status(sid?404:400).json({jsonrpc:'2.0',error:{code:-32000,message:sid?'Session not found':'Mcp-Session-Id required'},id:null});return;}await s.transport.handleRequest(req,res,req.body);}
const app=express();const PORT=Number(process.env['HEALTH_PORT']??'8080');app.get(['/health','/healthz'],(_q,r)=>r.json({status:'ok',service:'mcp-enterprise-operations-server'}));app.get('/readyz',(_q,r)=>r.json({status:'ready',service:'mcp-enterprise-operations-server'}));
async function main(){if(process.env['MCP_HTTP_ENABLED']==='true'){app.use(express.json());const sessions=new Map<string,Session>();app.all('/mcp',async(q,r,n)=>{try{q.headers.accept='application/json, text/event-stream';await handle(sessions,q,r);}catch(e){n(e);}});}else await server().connect(new StdioServerTransport());app.listen(PORT,()=>log('LOW','startup',`listening :${PORT}`));}
main().catch(e=>{log('CRITICAL','startup',e instanceof Error?e.message:String(e));process.exit(1);});
