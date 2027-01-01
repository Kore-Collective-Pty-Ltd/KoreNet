import { createHash } from 'node:crypto';

type Obj = Record<string, unknown>;
const SOURCE_NAMES = ['payments.metrics','vaults.status','liquidity.status','bank.management_status','ledger.finality','bridges.health','crypto.health','bonds.health','cards.health','atomic.metrics','nodedesk.management','gateways.convergence'] as const;
function object(v: unknown): Obj | undefined {
  return v && typeof v === 'object' && !Array.isArray(v) ? v as Obj : undefined;
}
function failed(v: unknown,depth=0): boolean {
  if (depth > 12) return true;
  if (Array.isArray(v)) return v.some(x=>failed(x,depth+1));
  const x=object(v);
  if (!x) return false;
  if (x.ok===false || x.success===false || x.isError===true || x.error ||
      (typeof x.httpStatus==='number' && (x.httpStatus<200 || x.httpStatus>=300)) ||
      (typeof x.status==='number' && (x.status<200 || x.status>=300)) ||
      (typeof x.status==='string' && ['ERROR','FAILED','UNAVAILABLE','UNAUTHORIZED','FORBIDDEN'].includes(x.status.toUpperCase()))) return true;
  return Object.values(x).some(y=>failed(y,depth+1));
}
function digest(v: unknown) { return createHash('sha256').update(JSON.stringify(v)).digest('hex'); }
function convergence(v: unknown) {
  const c=object(v);
  if (!c || c.classification!=='CATALOGUE_PARITY_NOT_DEPLOYMENT_EVIDENCE' || failed(c) ||
      !Array.isArray(c.missing) || c.missing.some(k=>typeof k!=='string'||!/^[a-z0-9-]{1,80}$/.test(k))) return null;
  return {missing:[...new Set(c.missing as string[])]};
}
export function projectCommandTower(dashboard: unknown, readiness: unknown, requirements: unknown, correlationId: string, observedAt = new Date().toISOString()) {
  const d=object(dashboard);
  const rows=d?.correlationId===correlationId && Array.isArray(d.sections) ? d.sections : [];
  const sections=SOURCE_NAMES.map(name=>{
    const matches=rows.map(object).filter(x=>x?.name===name);
    const row=matches.length===1?matches[0]:undefined;
    const result=object(row?.result);
    const valid=!!result&&!failed(result);
    return {name,status:row?.status==='RESPONSE_RECEIVED'&&valid?'RESPONSE_RECEIVED':row?.status==='RESPONSE_RECEIVED'?'ERROR':'UNAVAILABLE',
      evidenceDigest:row?.status==='RESPONSE_RECEIVED'&&valid?digest(result):null};
  });
  const cRows=rows.map(object).filter(x=>x?.name==='gateways.convergence'&&x.status==='RESPONSE_RECEIVED');
  const parity=cRows.length===1?convergence(cRows[0]?.result):null;
  const r=object(readiness), q=object(requirements), modes=object(q?.accessModes);
  const read=object(modes?.read), write=object(modes?.write), execute=object(modes?.execute);
  const validR=r?.classification==='BOB_MTLS_READINESS_RESPONSE'&&r.correlationId===correlationId&&r.executionAttempted===false&&!failed(r);
  const validQ=q?.classification==='PRODUCTION_EXECUTOR_CONTRACT'&&q.executionAttempted===false&&modes?.delegatedIdentityVerified===true&&!failed(q);
  return {schema:'korenet.command-tower.snapshot/v1',correlationId,observedAt,
    originClassification:'LOCAL_IMPLEMENTATION',policyDecision:'ALLOW_READ',sections,convergence:parity,
    execution:{
      delegatedRead:validQ&&read?.scopePresent===true?'OBSERVED':'NOT_VERIFIED',
      delegatedWrite:validQ&&write?.scopePresent===true?'OBSERVED':'NOT_VERIFIED',
      delegatedExecute:validQ&&execute?.scopePresent===true?'OBSERVED':validQ?'NOT_PRESENT':'NOT_VERIFIED',
      configuration:validQ&&['NOT_ENABLED','CONFIGURED_NOT_VERIFIED'].includes(String(execute?.state))?execute?.state:'NOT_VERIFIED',
      transportAndRegistry:validR&&r.transportAndRegistryReady===true?'OBSERVED_READY':validR?'NOT_READY':'NOT_VERIFIED',
      operatorEntitlement:'NOT_VERIFIED', dedicatedExecutionBinding:'NOT_VERIFIED', pnrPreflight:'NOT_VERIFIED',
      signedApproval:'REQUIRED', financialExecution:'NOT_AVAILABLE_HERE', executionAttempted:false,
      readinessDigest:validR?digest(r):null, requirementsDigest:validQ?digest(q):null,
      runbooks:validR&&Array.isArray(r.runbooks)?r.runbooks.map(object).filter(x=>typeof x?.runbookId==='string'&&/^RB-[A-Z0-9-]{1,100}$/.test(x.runbookId)).map(x=>({id:x!.runbookId,registryExecutable:x!.executable===true})):[],
      note:'Read-only evidence. Scope, transport and registry readiness are not resource entitlement, signed approval or execution.'
    }};
}
