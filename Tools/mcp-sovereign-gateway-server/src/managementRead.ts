import { createHash } from 'node:crypto';
import { MANAGEMENT_READS, GATEWAY_BRIDGE_COMPONENTS, HUB_REGISTRY, HUB_REGISTRY_DIGEST, type ManagementRead } from './managementRegistry.js';

type Obj = Record<string, unknown>;
function obj(v: unknown): Obj {
  if (!v || typeof v !== 'object' || Array.isArray(v)) throw new Error('Invalid management response object');
  return v as Obj;
}
const STATUS = new Set(['healthy','unhealthy','degraded','ready','not_ready','unavailable','operational','online','offline','connected','disconnected','active','inactive','pending','failed','blocked','unknown','ok','success']);
const COUNT = /^(count|totalCount|totalPayments|paymentCount|pendingCount|failedCount|completedCount|successCount|activeCount|bankCount|vaultCount|nodeCount|connectedCount|disconnectedCount|openBlockerCount|openFailureCount|requestCount|errorCount|totalTransfers|pendingTransfers|totalBanks|totalVaults)$/i;
const FLAG = /^(healthy|ready|operational|connected|available|converged|isRunning)$/i;
// Output only approved operational counts/status, never raw accounts, balances,
// identity, payment records, private keys, transaction references or documents.
export function managementProjection(value: unknown, depth = 0): Obj {
  if (depth > 5 || !value || typeof value !== 'object' || Array.isArray(value)) return {};
  const row = value as Obj;
  if (row.success === false || row.ok === false || row.isError === true || row.error) throw new Error('Downstream reported failure');
  const status = typeof row.status === 'number' ? row.status : row.httpStatus;
  if (typeof status === 'number' && (status < 200 || status >= 300)) throw new Error('Downstream reported non-success HTTP status');
  const out: Obj = {};
  for (const [key,v] of Object.entries(row)) {
    if (COUNT.test(key) && typeof v === 'number' && Number.isSafeInteger(v) && v >= 0) out[key] = v;
    else if (FLAG.test(key) && typeof v === 'boolean') out[key] = v;
    else if (/^(status|state|health|readiness)$/i.test(key) && typeof v === 'string' && STATUS.has(v.toLowerCase())) out[key] = v.toLowerCase();
    else if (/^(data|result|overview|metrics|dashboardStatus|statusBreakdown|serviceMetrics|report|summary|systemStatus|payload|health|readiness)$/i.test(key) && v && typeof v === 'object' && !Array.isArray(v)) {
      const child = managementProjection(v,depth+1);
      if (Object.keys(child).length) out[key] = child;
    }
  }
  return out;
}
// Only classify the known vault failure envelope for the exact named read.
// Treat downstream text as untrusted: never include paths, payloads, tokens,
// correlation IDs, or raw error messages in the gateway-facing error.
function vaultReadFailure(result: Obj, expectedOperation?: string): string {
  const fallback = 'Downstream MCP tool error';
  if (expectedOperation !== 'korevaults_getStatus' && expectedOperation !== 'korevaults_getOverview') return fallback;
  if (!Array.isArray(result.content) || result.content.length !== 1) return fallback;
  const block = result.content[0];
  if (!block || typeof block !== 'object' || Array.isArray(block)) return fallback;
  const {type, text} = block as Obj;
  if (type !== 'text' || typeof text !== 'string' || text.length > 8192) return fallback;
  try {
    const failure = obj(JSON.parse(text));
    if (failure.success !== false || failure.status !== 'ERROR' || failure.operation !== expectedOperation) return fallback;
    if (typeof failure.message !== 'string') return fallback;
    // Current server emits the first form; the deployed legacy image emits
    // the second. Match only its expected fixed route, never arbitrary paths.
    const legacyPath = expectedOperation === 'korevaults_getStatus'
      ? '/api/v1/vault/operations' : '/api/v1/vault-manager/dashboard';
    const status = /^KoreNet API response HTTP (401|403)$/.exec(failure.message)?.[1]
      ?? (failure.message === `KoreNet API GET ${legacyPath} -> HTTP 401` ? '401'
        : failure.message === `KoreNet API GET ${legacyPath} -> HTTP 403` ? '403' : undefined);
    if (status === '401') return 'Downstream vault API authentication rejected (reported HTTP 401)';
    if (status === '403') return 'Downstream vault API authorization denied (reported HTTP 403)';
  } catch { /* Malformed downstream payload remains a generic failure. */ }
  return fallback;
}
export function extractMcpRead(raw: unknown, expectedOperation?: string): unknown {
  const response = obj(raw);
  if (response.error || response.jsonrpc !== '2.0') throw new Error('Downstream MCP error or malformed envelope');
  const result = obj(response.result);
  if (result.isError === true) throw new Error(vaultReadFailure(result, expectedOperation));
  if (!Array.isArray(result.content) || result.content.length !== 1) throw new Error('Expected one downstream MCP result');
  const content = obj(result.content[0]);
  if (content.type !== 'text' || typeof content.text !== 'string' || content.text.length > 2*1024*1024) throw new Error('Invalid downstream MCP text result');
  return JSON.parse(content.text) as unknown;
}
export function managementReceipt(source: string, data: unknown) {
  const metrics = managementProjection(data);
  return { source, observedAt: new Date().toISOString(),
    responseDigest: createHash('sha256').update(JSON.stringify(data)).digest('hex'),
    observation: Object.keys(metrics).length ? 'REPORTED_OPERATIONAL_FIELDS' : 'NO_APPROVED_FIELDS',
    metrics, note:'Read-only projection; not proof of settlement, custody, spendable funds, institutional approval or independent certification.' };
}
export async function namedManagementRead(name: string, corrId: string,
  call: (server:string, tool:string, args:Record<string,unknown>, correlationId:string)=>Promise<unknown>) {
  if (!Object.prototype.hasOwnProperty.call(MANAGEMENT_READS,name)) throw new Error('Unknown management read');
  const entry = MANAGEMENT_READS[name as ManagementRead];
  return managementReceipt(entry.server + '/' + entry.tool,
    extractMcpRead(await call(entry.server,entry.tool,{...entry.args, correlationId:corrId},corrId),entry.tool));
}
export function gatewayBridgeInventory() {
  return { classification:'REPOSITORY_DECLARATIONS', source:'docs/omega-gap-matrix/03_COMPLETE_APPLICATION_REGISTER.json and config/fleet/mcp-hub.json',
    components:GATEWAY_BRIDGE_COMPONENTS,
    fleet:HUB_REGISTRY.filter(e=>/gateway|bridge|swiftnet|escrow|atomic-settlement|fastpass|controlplane|control-plane/i.test(e.key)),
    supplementalContracts:[
      {name:'Vale',contract:'GET /api/bridge/vale/status/{transferId}',state:'RESOURCE_AUTHORIZATION_REQUIRED'},
      {name:'Crypto',contract:'GET /api/crypto/balance/{address}; GET /api/crypto/transaction/{txHash}',state:'RESOURCE_AUTHORIZATION_REQUIRED'},
      {name:'Bond management',contract:'GET /api/v1/bond/list; GET /api/v1/bond/isin/{isin}',state:'RESOURCE_AUTHORIZATION_REQUIRED'},
      {name:'Cases',contract:'GET /cases/{id}; GET /cases/search',state:'RESOURCE_AUTHORIZATION_REQUIRED'},
      {name:'Cards',contract:'GET /api/v1/cards/{cardId}/mirror-group',state:'RESOURCE_AUTHORIZATION_REQUIRED'},
      {name:'Incidents',contract:'korenet_get_incidents (K-ALEF)',state:'SCOPED_AUTHORIZATION_REQUIRED'},
      {name:'USETTL / Node Desk',contract:'nodedesk.usettl_members; nodedesk.crossing_status; nodedesk.crossings_list',state:'EXISTING_CONTRACT_RUNTIME_UNVERIFIED'}
    ], note:'Inventory is not exhaustive proof of deployed estate; compare live discovery and authorization receipts.' };
}
export function compareGatewayCatalogue(mcp:unknown,control:unknown) {
  const m=obj(mcp), c=obj(control);
  if(!Array.isArray(m.mcpServers)||!Array.isArray(c.controlPlanes))throw new Error('Invalid gateway catalogue');
  const actual=new Set<string>();
  const duplicates:string[]=[];
  for(const [rows,key] of [[m.mcpServers,'server'],[c.controlPlanes,'key']] as const) {
    for(const r of rows){const v=obj(r)[key];if(typeof v!=='string'||!/^[a-z0-9-]{1,80}$/.test(v))throw new Error('Invalid gateway registry key');if(actual.has(v))duplicates.push(v);actual.add(v);}
  }
  const expected=HUB_REGISTRY.filter(e=>e.declaredDeployed&&(e.kind==='Mcp'||e.kind==='ControlPlane')).map(e=>e.key);
  // Older API replicas do not report a digest; that is unverified, not consistent.
  const reported=[m,c].map(x=>(x.registry as Obj|undefined)?.digest).filter((d):d is string=>typeof d==='string');
  const configurationDigest={expected:HUB_REGISTRY_DIGEST,
    state:reported.some(d=>d!==HUB_REGISTRY_DIGEST)?'MISMATCH':reported.length===2?'MATCH':'NOT_REPORTED'};
  return {expected:expected.length,observed:actual.size,missing:expected.filter(k=>!actual.has(k)),unexpected:[...actual].filter(k=>!expected.some(e=>e===k)),duplicates,configurationDigest,classification:'CATALOGUE_PARITY_NOT_DEPLOYMENT_EVIDENCE'};
}
export function operationEvidenceChecklist(domain:string) {
  const required:Record<string,readonly string[]> = {
    cases:['authenticated_case_owner','case_reference','evidence_pack','status_history','authorized_resolution'],
    incidents:['incident_reference','source_event','severity','assigned_owner','remediation_evidence','verified_closure'],
    cards:['cardholder_entitlement','issuer_authority','tokenized_card_reference','issuer_status_receipt','authorization_and_settlement_evidence'],
    vale:['authorized_transfer_reference','bridge_source_receipt','destination_posting_receipt','independent_reconciliation'],
    settlement:['authenticated_rail_settlement_receipt','beneficiary_bank_posting_receipt','matching_reference_amount_currency','reconciliation_receipt'],
    inbound:['authenticated_sender_and_recipient','immutable_message_id','durable_inbox_commit','idempotent_processing','acknowledgement_after_commit','sequence_gap_and_deadletter_reconciliation']
  };
  if(!Object.prototype.hasOwnProperty.call(required,domain))throw new Error('Unsupported evidence domain');
  return {domain,required:required[domain],verified:false,status:'REQUIREMENTS_ONLY',note:'This is an evidence checklist, not a case, incident, card, posting or execution receipt.'};
}
export async function managementDashboard(corrId:string, call:(name:string,correlationId:string)=>Promise<unknown>) {
  const names=['payments.metrics','vaults.status','liquidity.status','bank.management_status','ledger.finality','bridges.health','crypto.health','bonds.health','cards.health','atomic.metrics','nodedesk.management','gateways.convergence'];
  const sections: Array<{name:string; status:string; result?:unknown}>=[];
  // Bound fan-out to four concurrent reads. No mutations or automatic retries here.
  for(let i=0;i<names.length;i+=4){
    const batch=names.slice(i,i+4);
    const results=await Promise.allSettled(batch.map(name=>call(name,corrId)));
    results.forEach((r,j)=>sections.push(r.status==='fulfilled'?{name:batch[j],status:'RESPONSE_RECEIVED',result:r.value}:{name:batch[j],status:'UNAVAILABLE'}));
  }
  return {correlationId:corrId,sections,releaseDecision:'NOT_ASSESSED',
    note:'Source responses are not financial or MQSGA certification. Missing/failed data remains unavailable.'};
}
